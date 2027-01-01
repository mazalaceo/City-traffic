// Pure calculations shared by browser and Node checks.
'use strict';
const CityLogic = (() => {
  function restoreMap(map) {
    if(!map.shapes)return map;
    const bytes=Uint8Array.from(atob(map.shapes),c=>c.charCodeAt(0));let p=0;
    function integer(){
      let n=0,factor=1,b;
      do{if(p>=bytes.length)throw new Error('Incomplete road shape');b=bytes[p++];n+=(b&127)*factor;factor*=128;}while(b&128);
      return n%2?-(n+1)/2:n/2;
    }
    let globalX=0,globalY=0;
    for(const road of map.roads){
      const count=integer();
      if(!road){if(count)throw new Error('Shape without a road');continue;}
      const points=[];let x=map.globalShapes?globalX:0,y=map.globalShapes?globalY:0;
      for(let i=0;i<count;i++){x+=integer();y+=integer();points.push([x/10,y/10]);}
      road[2]=points;globalX=x;globalY=y;
    }
    if(p!==bytes.length)throw new Error('Extra road geometry');delete map.shapes;return map;
  }
  function decode(bytes) {
    if(bytes.length<10 || String.fromCharCode(...bytes.slice(0,4))!=='CTD4') throw new Error('Invalid city positions');
    const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
    const n=view.getUint16(4,true),pieces=view.getUint32(6,true),frames=[],tracks=[],trig=[];
    let p=10;
    for(let i=0;i<n;i++,p+=2)frames.push({t:view.getUint16(p,true),rows:[],byId:new Map()});
    for(let i=0;i<3600;i++,p+=2)trig.push(view.getInt16(p,true));
    for(let i=0;i<pieces;i++) {
      const id=view.getUint16(p,true),start=view.getUint16(p+2,true),count=view.getUint16(p+4,true);p+=6;
      if(start+count>n)throw new Error('Invalid position time');
      tracks.push({id,start,rows:Array.from({length:count},()=>({id}))});
    }
    function integer() {
      let value=0,factor=1,b;
      do {
        if(p>=bytes.length || factor>2**35)throw new Error('Incomplete position difference');
        b=bytes[p++];value+=(b&127)*factor;factor*=128;
      }while(b&128);
      return value%2 ? -(value+1)/2 : value/2;
    }
    const names=['lane','x','y','angle','speed','wait','loss','routeIndex','epoch'];
    const scales=[1,10,10,10,100,1,10,1,1];
    for(const c of [0,3,4,1,2,5,6,7,8]) for(const track of tracks) {
      let value=0;
      for(let j=0;j<track.rows.length;j++) {
        const row=track.rows[j];let step=integer();
        if((c===1 || c===2) && j) {
          const previous=track.rows[j-1],offset=c===1?0:900;
          const a=trig[(Math.round(previous.angle*10)+offset)%3600]*Math.round(previous.speed*100);
          const b=trig[(Math.round(row.angle*10)+offset)%3600]*Math.round(row.speed*100);
          step+=Math.floor((a+b+50000)/100000);
        }
        value+=step;row[names[c]]=value/scales[c];
      }
    }
    for(const track of tracks) track.rows.forEach((row,j)=>{
      frames[track.start+j].rows.push(row);frames[track.start+j].byId.set(row.id,row);
    });
    if(p!==bytes.length)throw new Error('Extra position bytes');
    return frames;
  }
  function interpolate(a, b, f) {
    if (!b || a.epoch !== b.epoch || Math.hypot(a.x - b.x, a.y - b.y) > 150) return a;
    const turn = ((b.angle - a.angle + 540) % 360) - 180;
    return { ...a, x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f, angle: a.angle + turn * f };
  }
  function reason(id, rows) {
    const byId = rows instanceof Map ? rows : new Map(rows.map(r => [r[0], r])), seen = new Set(), chain = [];
    let current = id;
    while (byId.has(current) && !seen.has(current)) {
      seen.add(current); chain.push(current);
      const row = byId.get(current);
      if (row[1] !== 2 && !(row[1]===4 && row[2].length===1 && byId.has(row[2][0]))) return { code: row[1], targets: row[2], chain };
      current = row[2][0];
    }
    return { code: 0, targets: [], chain, unresolved: current };
  }
  function queues(frame, lanes, roads = []) {
    const byLane = new Map();
    for (const row of frame.rows) if (row.speed < 0.1) {
      const key = row.lane;
      if (!byLane.has(key)) byLane.set(key, []);
      byLane.get(key).push(row);
    }
    // A queue is a contiguous group; nearby lanes and distant stops are separate.
    let best = [];
    for (const [lane,cars] of byLane) {
      const points=roads[lanes[lane]?.[1]]?.[2];
      function distance(car) {
        if(!points)return car.x;
        let along=0,best=Infinity,result=0;
        for(let i=1;i<points.length;i++){
          const a=points[i-1],b=points[i],dx=b[0]-a[0],dy=b[1]-a[1],length=Math.hypot(dx,dy);
          const f=Math.max(0,Math.min(1,((car.x-a[0])*dx+(car.y-a[1])*dy)/(length*length||1)));
          const gap=Math.hypot(car.x-a[0]-f*dx,car.y-a[1]-f*dy);
          if(gap<best){best=gap;result=along+f*length;}along+=length;
        }
        return result;
      }
      const positions=new Map(cars.map(car=>[car.id,distance(car)]));
      cars.sort((a,b)=>positions.get(a.id)-positions.get(b.id)||a.y-b.y);
      let group = [];
      for (const car of cars) {
        if (group.length && (points ? positions.get(car.id)-positions.get(group.at(-1).id) : Math.hypot(car.x-group.at(-1).x,car.y-group.at(-1).y)) > 15) group = [];
        group.push(car);
        if (group.length > best.length) best = group.slice();
      }
    }
    return best;
  }
  function topQueues(frame,lanes,roads) {
    let remaining=frame.rows;const result=[];
    for(let i=0;i<10;i++) {
      const queue=queues({rows:remaining},lanes,roads);if(!queue.length)break;
      result.push(queue);const ids=new Set(queue.map(c=>c.id));remaining=remaining.filter(c=>!ids.has(c.id));
    }
    return result;
  }
  function longest(frame) {
    return frame.rows.reduce((a, b) => !a || b.wait > a.wait ? b : a, null);
  }
  function splitPath(points,x,y) {
    let best=Infinity,index=0,projection=points[0];
    for(let i=0;i<points.length-1;i++) {
      const a=points[i],b=points[i+1],dx=b[0]-a[0],dy=b[1]-a[1];
      const f=Math.max(0,Math.min(1,((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy||1)));
      const p=[a[0]+f*dx,a[1]+f*dy],d=Math.hypot(x-p[0],y-p[1]);
      if(d<best){best=d;index=i;projection=p;}
    }
    return [points.slice(0,index+1).concat([projection]),[projection].concat(points.slice(index+1))];
  }
  function clock(t) {
    const seconds = Math.floor(t), hours = 8 + Math.floor(seconds / 3600);     // ASSUMED: the run starts at 08:00
    return [hours, Math.floor(seconds / 60) % 60, seconds % 60].map(n => String(n).padStart(2, '0')).join(':');
  }
  return { topQueues, decode, restoreMap, interpolate, reason, queues, longest, splitPath, clock };
})();
if (typeof module !== 'undefined') module.exports = CityLogic;
