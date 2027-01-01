// Canvas drawing, camera and touch gestures. Coordinates are map metres.
'use strict';
class CityDraw {
  constructor(canvas, map, picked, moved) {
    this.canvas = canvas; this.ctx = canvas.getContext('2d'); this.map = map;
    this.camera = { x: 0, y: 0, scale: 1 }; this.selected = null; this.route = null;
    this.background = document.createElement('canvas'); this.backgroundKey = '';
    this.colour = 'speed'; this.lastRoadDraw = -Infinity; this.visible = [];
    this.pointers = new Map(); this.origins = new Map(); this.dragged = false;
    canvas.addEventListener('pointerdown', e => {
      canvas.setPointerCapture(e.pointerId); this.pointers.set(e.pointerId, [e.clientX, e.clientY]);
      this.origins.set(e.pointerId,[e.clientX,e.clientY]);
      this.dragged = this.pointers.size>1;
    });
    canvas.addEventListener('pointermove', e => {
      if (!this.pointers.has(e.pointerId)) return;
      const old = this.pointers.get(e.pointerId), points = [...this.pointers.values()];
      if (points.length === 2) {
        const other = [...this.pointers.entries()].find(([id]) => id !== e.pointerId)[1];
        const before = Math.hypot(old[0] - other[0], old[1] - other[1]);
        const after = Math.hypot(e.clientX - other[0], e.clientY - other[1]);
        if (before > 0) this.zoom(after / before);
      } else {
        this.camera.x -= (e.clientX - old[0]) / this.camera.scale;
        this.camera.y += (e.clientY - old[1]) / this.camera.scale;
      }
      const origin=this.origins.get(e.pointerId);
      if (Math.hypot(e.clientX - origin[0], e.clientY - origin[1]) > 2) this.dragged = true;
      this.pointers.set(e.pointerId, [e.clientX, e.clientY]); moved();
    });
    canvas.addEventListener('pointerup', e => {
      this.pointers.delete(e.pointerId); this.origins.delete(e.pointerId);
      if (!this.dragged && this.pointers.size === 0) {
        const box = canvas.getBoundingClientRect(), x = e.clientX - box.left, y = e.clientY - box.top;
        const near = this.visible.map(v => ({ v, d: Math.hypot(this.screen(v.x,v.y)[0]-x,this.screen(v.x,v.y)[1]-y) }))
          .filter(p => p.d < 18).sort((a,b) => a.d-b.d)[0];
        if (near) picked(near.v.id);
      }
    });
    canvas.addEventListener('pointercancel', e => this.pointers.delete(e.pointerId));
    canvas.addEventListener('wheel', e => {
      e.preventDefault(); this.zoom(Math.exp(-e.deltaY * 0.001)); moved();
    }, { passive: false });
    this.resize(); this.reset();
    window.addEventListener('resize', () => this.resize());
  }
  resize() {
    const r = this.canvas.getBoundingClientRect(); this.width = r.width; this.height = r.height;
    this.ratio = Math.min(devicePixelRatio || 1, 2);
    this.canvas.width = this.background.width = Math.round(r.width * this.ratio);
    this.canvas.height = this.background.height = Math.round(r.height * this.ratio);
    this.backgroundKey = '';
  }
  reset(all = false) {
    const b = this.map.bounds;
    this.camera = { x: (b[0]+b[2])/2, y: (b[1]+b[3])/2,
      scale: Math.min(this.width/(b[2]-b[0]), this.height/(b[3]-b[1])) * 0.93 };
    if(this.map.startCenter && !all){this.camera.x=this.map.startCenter[0];this.camera.y=this.map.startCenter[1];this.camera.scale=this.width/6000;}
    this.backgroundKey = '';
  }
  zoom(factor) { this.camera.scale = Math.max(0.002, Math.min(20, this.camera.scale * factor)); this.backgroundKey = ''; }
  focus(row, zoom = false) {
    if(this.camera.x===row.x && this.camera.y===row.y && (!zoom || this.camera.scale>=2.4)) return;
    this.camera.x = row.x; this.camera.y = row.y;
    if (zoom) this.camera.scale = Math.max(2.4, this.camera.scale);
    this.backgroundKey = '';
  }
  screen(x,y) { const c=this.camera; return [(x-c.x)*c.scale+this.width/2,(c.y-y)*c.scale+this.height/2]; }
  line(ctx, points) {
    points.forEach(([x,y],i) => { const p=this.screen(x,y); i ? ctx.lineTo(...p) : ctx.moveTo(...p); });
  }
  roadImage(frame) {
    const c=this.camera, key=[c.x,c.y,c.scale,this.width,this.height,this.colour].join(':');
    const now=performance.now();
    if (key===this.backgroundKey && (this.roadTime===frame.t || now-this.lastRoadDraw<250)) return;
    this.backgroundKey=key; this.roadTime=frame.t; this.lastRoadDraw=now;
    const ctx=this.background.getContext('2d'); ctx.setTransform(this.ratio,0,0,this.ratio,0,0);
    ctx.fillStyle='#e5ecea'; ctx.fillRect(0,0,this.width,this.height);
    const stats=new Map();
    for (const v of frame.rows) {
      const edge=this.map.lanes[v.lane]?.[1]; if (edge===undefined || edge<0) continue;
      if (!stats.has(edge)) stats.set(edge,[0,0,0]);
      const s=stats.get(edge); s[0]+=v.speed; s[1]++; s[2]+=v.speed<0.1 ? 1 : 0;
    }
    const colourOf=edge=>{const s=stats.get(edge);return !s?'#bac7c6':s[0]/s[1]<0.1?'#c43b4b':s[0]/s[1]<5?'#cf8034':'#277fa1';};
    for(const [shape,edges] of this.map.junctions||[]) {
      const p=this.screen(...shape[0]);if(p[0]<-100||p[0]>this.width+100||p[1]<-100||p[1]>this.height+100)continue;
      ctx.beginPath();this.line(ctx,shape);ctx.closePath();ctx.fillStyle=colourOf(edges.find(e=>stats.has(e))??edges[0]);ctx.fill();
    }
    if(c.scale>0.3){ctx.beginPath();ctx.strokeStyle='#a6b7b5';ctx.lineWidth=Math.max(1,3.2*c.scale);
      for(const shape of this.map.turns||[]){const p=this.screen(...shape[0]);if(p[0]>-60&&p[0]<this.width+60&&p[1]>-60&&p[1]<this.height+60)this.line(ctx,shape);}ctx.stroke();}
    const groups=Array.from({length:8},()=>[]), labels=[];
    this.map.roads.forEach((road,index) => {
      if (!road) return;
      if(c.scale<0.2 && (this.map.importance?.[index]??10)<8 && !stats.get(index)?.[2])return;
      const shape=road[2], a=this.screen(...shape[0]), b=this.screen(...shape.at(-1));
      const margin=Math.max(10,road[3]*c.scale);
      if (Math.max(a[0],b[0]) < -margin || Math.min(a[0],b[0]) > this.width+margin ||
          Math.max(a[1],b[1]) < -margin || Math.min(a[1],b[1]) > this.height+margin) return;
      const s=stats.get(index), speed=s ? s[0]/s[1] : -1;
      const colour=!s ? 0 : this.colour==='standing' ? (s[2]>0 ? 3 : 1) : speed<0.1 ? 3 : speed<5 ? 2 : 1;
      groups[colour+((this.map.importance?.[index]??10)>=12?4:0)].push(shape);
      if (c.scale>0.15 && /[А-Яа-яӨөҮүЁё]/.test(road[1]) && labels.length<60) labels.push([road[1],a]);
    });
    groups.forEach((shapes,i) => {const colour=['#bac7c6','#277fa1','#cf8034','#c43b4b'][i%4];
      ctx.beginPath(); ctx.strokeStyle=colour; ctx.lineWidth=Math.max(i>=4?1.8:0.7,Math.min(i>=4?14:5,c.scale*(i>=4?10:3.2)));
      for (const points of groups[i]) this.line(ctx,c.scale<0.03 ? [points[0],points.at(-1)] : points);
      ctx.stroke();
    });
    ctx.font='12px system-ui'; ctx.fillStyle='#21424b';
    const names=new Set();
    for (const [name,p] of labels) if (!names.has(name) && p[0]>0 && p[0]<this.width-100 && p[1]>25 && p[1]<this.height-30 && !(p[0]>this.width-180 && p[1]>this.height-100)) {
      names.add(name); ctx.fillText(name,p[0]+4,p[1]-5);
    }
  }
  draw(frame, next, fraction) {
    this.roadImage(frame);
    const ctx=this.ctx, c=this.camera; ctx.setTransform(1,0,0,1,0,0);
    ctx.drawImage(this.background,0,0); ctx.setTransform(this.ratio,0,0,this.ratio,0,0);
    const chosen=frame.byId.get(this.selected);
    if (this.route) {
      for (const future of [false,true]) {
        ctx.beginPath(); ctx.strokeStyle=future ? '#884aaf' : this.routeUnknown ? '#879399' : '#075c5c'; ctx.lineWidth=3;
        ctx.setLineDash(future ? [8,6] : []);
        this.route.forEach((edge,i) => {
          let points=this.map.roads[edge]?.[2]; if(!points)return;
          if(chosen && i===chosen.routeIndex) points=CityLogic.splitPath(points,chosen.x,chosen.y)[future?1:0];
          else if ((i>(chosen?.routeIndex ?? (this.routeFinished ? this.route.length : -1))) !== future) return;
          this.line(ctx,points);
        }); ctx.stroke();
      }
      ctx.setLineDash([]);
      for (const [label,edge,last] of [['Start',this.route[0],false],['End',this.route.at(-1),true]]) {
        const points=this.map.roads[edge]?.[2]; if (!points) continue;
        const p=this.screen(...(last?points.at(-1):points[0]));
        ctx.fillStyle='#34435a'; ctx.fillRect(p[0]-3,p[1]-3,6,6); ctx.fillText(label,p[0]+6,p[1]);
      }
    }
    this.visible=[];
    if (c.scale>0.35 || chosen) for (const a of frame.rows) {
      if (c.scale<=0.35 && a.id!==this.selected) continue;
      const row=CityLogic.interpolate(a,next?.byId.get(a.id),fraction), p=this.screen(row.x,row.y);
      if (p[0]<-20 || p[0]>this.width+20 || p[1]<-20 || p[1]>this.height+20) continue;
      this.visible.push(row);
      ctx.save(); ctx.translate(...p); ctx.rotate(row.angle*Math.PI/180);
      ctx.fillStyle=row.id===this.selected ? '#9c36bb' : row.speed<0.1 ? '#c43b4b' : '#167689';
      ctx.fillRect(-0.9*c.scale,0,1.8*c.scale,5*c.scale);
      ctx.fillStyle='#163743';ctx.fillRect(-0.7*c.scale,0.7*c.scale,1.4*c.scale,0.8*c.scale);
      if(row.speed<0.1 || next?.byId.get(row.id)?.speed<row.speed){ctx.fillStyle='#ff2535';ctx.fillRect(-0.9*c.scale,4.5*c.scale,0.45*c.scale,0.5*c.scale);ctx.fillRect(0.45*c.scale,4.5*c.scale,0.45*c.scale,0.5*c.scale);}
      ctx.restore();
      if (row.id===this.selected) {
        ctx.beginPath(); ctx.strokeStyle='#9425af'; ctx.lineWidth=2;
        ctx.arc(p[0],p[1],Math.max(9,6*c.scale),0,2*Math.PI); ctx.stroke();
      }
    }
    for(const queue of this.queues||[]){const p=this.screen(queue.at(-1).x,queue.at(-1).y);ctx.beginPath();ctx.fillStyle='#b21f39';ctx.arc(...p,12,0,Math.PI*2);ctx.fill();ctx.fillStyle='white';ctx.font='bold 12px system-ui';ctx.fillText(String(queue.length),p[0]-6,p[1]+4);}
    for(const light of c.scale>=2.4?this.signals||[]:[]) {const p=this.screen(light[1],light[2]);if(p[0]<-20||p[0]>this.width+20||p[1]<-20||p[1]>this.height+20)continue;ctx.fillStyle=light[3]==='r'?'#ed2438':light[3]==='y'?'#facb28':light[3]==='g'?'#1eb96e':'#788782';ctx.fillRect(p[0]-8,p[1]-3,16,6);ctx.strokeStyle='#253b42';ctx.strokeRect(p[0]-8,p[1]-3,16,6);}
    if (this.light) {
      const p=this.screen(this.light[1],this.light[2]); ctx.fillStyle='#e01d38';
      ctx.fillRect(p[0]-5,p[1]-5,10,10); ctx.strokeStyle='white';ctx.strokeRect(p[0]-6,p[1]-6,12,12);
    }
  }
}
