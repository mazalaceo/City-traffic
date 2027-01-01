// Page controls. Data loading, calculations and map drawing live separately.
'use strict';
(async () => {
  if(typeof cityWords==='function')cityWords();
  const word=t=>window.cityWord?.(t)||t;
  const el=id=>document.getElementById(id), status=el('status');
  const state={ t:2, playing:false, selected:null, following:false, frame:null, next:null,
    query:null, busy:false, generation:0, fraction:0, car:null, renderCount:0 };
  let painter, map, run, catalog, idIndex;
  function message(text,error=false) { status.textContent=text; status.classList.toggle('error',error); }
  function pause() { state.playing=false; el('play').textContent=word('Play'); }
  function street(edge) { return map.roads[edge]?.[1] || 'Unnamed street'; }
  function paragraph(text,cls='') {
    const p=document.createElement('p'); p.textContent=text; p.className=cls; el('detail').appendChild(p); return p;
  }
  function jump(text, action) {
    const b=document.createElement('button'); b.textContent=text; b.onclick=action; el('detail').appendChild(b);
  }
  function explain() {
    const box=el('detail'); box.replaceChildren();
    if (state.selected===null) return;
    const id=state.selected, v=state.frame.byId.get(id), car=state.car;
    const h=document.createElement('h1'); h.textContent='Car '+catalog[id][0]; box.appendChild(h);
    jump(state.following?'Stop following':'Follow this car',()=>{state.following=!state.following;explain();});
    if (!car) { paragraph('Opening the trip…'); return; }
    const top=document.createElement('div'); top.id='why'; box.appendChild(top);
    paragraph('From '+street(car.route[0])+' to '+street(car.route.at(-1))+'.');
    paragraph('Planned departure '+CityLogic.clock(car.depart)+'. Planned arrival time is unknown.');
    if (!v) {
      const pending=state.query?.[2].includes(id);
      const text=state.t<car.depart ? 'This car is not due yet.' : pending ?
        'Waiting to enter the road; the simulator has not inserted this car.' :
        car.arrival>=0 && state.t>=car.arrival ? 'This trip has finished.' :
        'Position not recorded now. It may be between samples, outside this district, or temporarily removed.';
      paragraph(text,'cause');
      const delay=car.actual_depart<0 || state.t<car.actual_depart ? Math.max(0,state.t-car.depart) : car.depart_delay;
      paragraph('Entry delay so far: '+Math.round(delay)+' s. Driving delay now is unknown.');
      if (state.t<car.actual_depart && car.actual_depart>=0) jump('Go to departure',()=>seek(Math.min(run.end,car.actual_depart+1)));
      return;
    }
    if(v.epoch)paragraph('The computer removed and returned this car. Its earlier route is uncertain.');
    const lane=map.lanes[v.lane], edge=lane?.[1];
    paragraph(street(edge)+' · '+(v.speed*3.6).toFixed(1)+' km/h.');
    paragraph('Delay so far: '+Math.round(v.loss+car.depart_delay)+' s (time lost while driving and entering).');
    if (v.speed<0.1) paragraph('Standing for '+Math.round(v.wait)+' s, since '+CityLogic.clock(state.frame.t-v.wait)+'.');
    else paragraph('Moving now.');
    paragraph(lane?.[0].startsWith(':') ? 'Inside a junction.' : 'Approaching a junction.','key');
    if (v.wait<=10 || v.speed>=0.1) { paragraph(v.speed<0.1?'We look for a cause after a stop exceeds 10 seconds.':'No standing reason is needed.'); return; }
    const reason=CityLogic.reason(id,state.query?.[1]||[]), leader=reason.chain.length>1;
    const prefix=leader ? 'The car ahead stands; following '+(reason.chain.length-1)+' car'+(reason.chain.length>2?'s':'')+' reaches a car that ' : 'This car ';
    const texts={0:leader?'has no recorded cause for standing.':'has no recorded cause for standing.',1:'waits at a red light.',
      3:'waits for a gap: the linked cars have priority.',4:'cannot fit behind the last car in the next road.',5:'reports a blocked move into a needed lane.',6:'waits to enter the road.',7:'is stopped for parking.',8:'waits for a gap: cars on the main road have priority.'};
    top.appendChild(paragraph(prefix+(texts[reason.code]||texts[0]),'cause'));
    const noted=state.query?.[1].find(r=>r[0]===reason.chain.at(-1))?.[4];if(noted)paragraph('What is seen: '+noted+'.');
    paragraph('Recorded at '+CityLogic.clock(state.query?.[0]??state.frame.t)+'. More detail is under How we know this.','key');
    if (leader) paragraph('The queue begins at car '+catalog[reason.chain.at(-1)][0]+' because it '+(texts[reason.code]||texts[0]));
    if (leader) jump('Go to the head of the queue',()=>select(reason.chain.at(-1)));
    if (reason.code===1) jump('Go to the red light',()=>{
      state.following=false; painter.light=reason.targets;
      painter.focus({x:reason.targets[1],y:reason.targets[2]},true);
    });
    if ([3,4,5,8].includes(reason.code)) for (const target of reason.targets)
      jump('Go to car '+catalog[target][0],()=>select(target));
  }
  async function select(id) {
    if (id<0 || id>=catalog.length) return;
    state.selected=id; state.following=true; state.car=null;
    painter.selected=id; painter.route=null; painter.light=null;
    const row=state.frame.byId.get(id);
    if (row) painter.focus(row,true);
    else {
      const start=map.roads[catalog[id][4]]?.[2]?.[0];
      if (start) painter.focus({x:start[0],y:start[1]},true);
    }
    explain();
    try {
      const group=await CityData.load('cars-'+Math.floor(id/512));
      if (state.selected!==id) return;
      state.car=group[id%512];
      if(!state.car){paragraph('This car is outside the district sample. Open the whole-city recording for its trip.');return;}
      painter.route=state.car.route; explain();
    } catch(error) { message(error.message,true); }
  }
  async function seek(t) {
    const serial=++state.generation;
    state.busy=true; t=Math.max(run.t0,Math.min(run.end,t));
    const sampleTime=Math.floor(t/run.step)*run.step;
    const chunk=Math.floor((sampleTime-1)/run.chunk);
    try {
      const [frames,queries]=await Promise.all([CityData.load('positions-'+chunk),CityData.load('reasons-'+chunk)]);
      let frame=frames[0], next;
      for (let i=0;i<frames.length;i++) if (frames[i].t<=t) {frame=frames[i];next=frames[i+1];}
      if (!next && frame.t<run.end ) next=(await CityData.load('positions-'+(chunk+1)))[0];
      let query=queries.findLast(q=>q[0]<=t);
      if (!query && chunk>0) query=(await CityData.load('reasons-'+(chunk-1))).at(-1);
      if (serial!==state.generation) return;
      state.frame=frame; state.next=next;state.query=query;state.t=t;state.fraction=(t-frame.t)/run.step;
      const states=new Map((query?.[3]||[]).map(l=>[l[0]+':'+l[1],l[2].toLowerCase()]));
      painter.signals=Object.entries(map.signals||{}).map(([id,p])=>[id,p[0],p[1],states.get(id)||'?']);
      painter.queues=CityLogic.topQueues(frame,map.lanes,map.roads);
      const list=el('queueList');list.replaceChildren();
      for(const queue of painter.queues){const b=document.createElement('button');b.textContent=queue.length+' cars · '+street(map.lanes[queue.at(-1).lane]?.[1]);b.onclick=()=>select(queue.at(-1).id);list.appendChild(b);}
      CityData.retain(chunk); el('time').value=t;el('clock').textContent=CityLogic.clock(t);
      const rows=query?.[1]||[], observed=rows.filter(r=>r[3]>10), byId=new Map(rows.map(r=>[r[0],r]));
      const unknown=observed.filter(r=>CityLogic.reason(r[0],byId).code===0).length;
      // Resolve chains once per queried instant, not for every animation frame.
      const share=observed.length ? Math.round(100*unknown/observed.length)+'%' : 'unknown (no long stops)';
      message(frame.rows.length.toLocaleString()+' cars on recorded roads · '+(query?.[2].length??'unknown')+
        ' waiting to enter · cause not recorded: '+share+(run.sample?' · five-minute district sample':''));
      if (state.selected!==null) explain();
    } catch(error) { pause();message(error.message,true); }
    finally { if (serial===state.generation) state.busy=false; }
  }
  try {
    // Draw roads before catalogues or a time piece have finished loading.
    [map,run]=await Promise.all([CityData.load('map'),CityData.load('run')]);
    Object.assign(map,await CityData.load('junctions'));
    painter=new CityDraw(el('map'),map,select,()=>{state.following=false;});
    const empty={t:-1,rows:[],byId:new Map()};painter.draw(empty,null,0);
    let firstPicture=null;
    requestAnimationFrame(()=>requestAnimationFrame(()=>{
      firstPicture=performance.now();
      if(window.__cityExplorer)window.__cityExplorer.firstPicture=firstPicture;
    }));
    catalog=await CityData.load('catalog'); idIndex=new Map(catalog.map((v,i)=>[v[0],i]));
    state.t=run.t0;el('time').min=run.t0;el('time').max=run.end;
    await seek(run.sample?run.t0:(run.peak_time??run.t0));el('play').disabled=false;
    el('quality').textContent=run.interpolation ? 'VERIFIED midpoint position error on unchanged lanes: RMS '+
      run.interpolation.rms_m.toFixed(2)+' m; 95% at most '+run.interpolation.p95_upper_m.toFixed(2)+
      ' m; maximum '+run.interpolation.max_m.toFixed(2)+' m. Lane changes and removals excluded. Positions rounded to 0.1 m. '+
      'Unknown root reason across the morning: '+(100*run.unknown_root_share).toFixed(1)+'% of '+run.observations+' long stops.' :
      'District sample. Full-morning interpolation results are in the complete package.';
    el('play').onclick=()=>{state.playing=!state.playing;el('play').textContent=word(state.playing?'Pause':'Play');};
    el('time').oninput=()=>{pause();seek(Number(el('time').value));};
    el('search').onsubmit=e=>{
      e.preventDefault(); const value=el('car').value.trim(), id=idIndex.get(value)??idIndex.get('v'+value);
      if (id===undefined) message('No scheduled car has that number.',true); else select(id);
    };
    el('random').onclick=()=>{
      if (!state.frame.rows.length) {message('No cars are on recorded roads now.');return;}
      select(state.frame.rows[Math.floor(Math.random()*state.frame.rows.length)].id);
    };
    el('longest').onclick=()=>{const row=CityLogic.longest(state.frame);if(row)select(row.id);};
    el('queue').onclick=()=>{
      const queue=CityLogic.queues(state.frame,map.lanes,map.roads);
      if(queue.length) {select(queue.at(-1).id);message('This queue has '+queue.length+' standing cars.');}
      else message('No standing queue is recorded now.');
    };
    el('plus').onclick=()=>painter.zoom(2);el('minus').onclick=()=>painter.zoom(0.5);
    el('all').onclick=()=>{state.following=false;painter.reset(true);};
    el('reset').onclick=()=>{state.following=false;painter.reset();};
    el('colour').onchange=()=>{painter.colour=el('colour').value;painter.backgroundKey='';};
    let previous=performance.now();
    function tick(now) {
      const elapsed=Math.min(0.1,(now-previous)/1000); previous=now;
      if (state.playing&&!state.busy) {
        const nextTime=Math.min(run.end,state.t+elapsed*Number(el('speed').value));
        if (Math.floor(nextTime/2)!==Math.floor(state.t/2)) seek(nextTime);
        else {state.t=nextTime;state.fraction=(state.t-state.frame.t)/run.step;el('clock').textContent=CityLogic.clock(state.t);el('time').value=state.t;}
        if(nextTime===run.end)pause();
      }
      if (state.following&&state.selected!==null) {
        const a=state.frame.byId.get(state.selected);
        if(a)painter.focus(CityLogic.interpolate(a,state.next?.byId.get(a.id),state.fraction));
      }
      painter.routeFinished=state.car?.arrival>=0 && state.t>=state.car.arrival;
      painter.routeUnknown=state.car?.first_lift!==undefined && state.t>=state.car.first_lift;
      painter.draw(state.frame,state.next,state.fraction);state.renderCount++;
      requestAnimationFrame(tick);
    }
    window.__cityExplorer={state,painter,seek,select,firstPicture,run,map,catalog};
    requestAnimationFrame(tick);
  } catch(error) {message(error.message+' Build the city package as described in README.md.',true);}
})();
