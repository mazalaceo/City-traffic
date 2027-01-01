// Run the actual page scripts with a small stand-in screen, not a browser.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {pathToFileURL,fileURLToPath}=require('node:url');
const {performance}=require('node:perf_hooks');
async function exercise(width) {
  const elements=new Map(),draws={rectangles:0},folder=path.resolve(process.argv[2]);let context;
  function element(tag) {
    const result={tagName:tag,dataset:{},textContent:'',value:'',disabled:false,children:[],listeners:{},
      classList:{toggle(){}},remove(){},setPointerCapture(){},
      addEventListener(name,fn){this.listeners[name]=fn;},
      appendChild(child){this.children.push(child);return child;},replaceChildren(){this.children=[];},
      getBoundingClientRect(){return {left:0,top:0,width,height:400};}};
    if(tag==='canvas')result.getContext=()=>new Proxy({}, {get(target,key){
      if(key==='fillRect')return ()=>draws.rectangles++;
      return target[key]??(()=>{});},set(target,key,value){target[key]=value;return true;}});
    return result;
  }
  const document={body:{dataset:{}},createElement:element,
    getElementById(id){if(!elements.has(id))elements.set(id,element(id==='map'?'canvas':id));return elements.get(id);},
    head:{appendChild(script){queueMicrotask(()=>{
      try {vm.runInContext(fs.readFileSync(fileURLToPath(script.src),'utf8'),context);script.onload?.();}
      catch(error){script.onerror?.(error);}
    });}}};
  context=vm.createContext({document,location:{href:pathToFileURL(path.join(folder,'index.html')).href},
    URL,Uint8Array,DataView,Map,Set,TextDecoder,performance,Math,Promise,console,
    atob:s=>Buffer.from(s,'base64').toString('binary'),devicePixelRatio:1,
    requestAnimationFrame(fn){context.tick=fn;},addEventListener(){}});
  context.window=context;document.getElementById('speed').value='20';
  for(const file of ['inflate.js','city_logic.js','city_data.js','city_draw.js','city_words.js','city_app.js']) {
    const result=vm.runInContext(fs.readFileSync(path.join(folder,file),'utf8'),context);
    if(result?.then)await result;
  }
  document.getElementById('language').onclick();
  assert(document.getElementById('translation').textContent.includes('Machine-written'));
  assert.equal(document.getElementById('play').textContent,'Тоглуулах');
  document.getElementById('language').onclick();
  const app=context.__cityExplorer;
  assert(app,document.getElementById('status').textContent);
  assert(app.state.frame.rows.length>0);
  await app.seek(200);await app.select(app.state.frame.rows[0].id);
  assert(app.state.car);assert(app.painter.route.length>0);assert(app.painter.camera.scale*5>=12);
  const arrival=app.state.car.arrival, frame=app.state.frame;
  app.state.car.arrival=100;app.state.frame={...frame,byId:new Map()};
  context.tick(performance.now());assert(app.painter.routeFinished);
  app.state.car.arrival=arrival;app.state.frame=frame;
  app.state.car.first_lift=100;context.tick(performance.now());assert(app.painter.routeUnknown);
  delete app.state.car.first_lift;

  assert(document.getElementById('detail').children.some(p=>p.textContent.includes('Planned departure')));
  app.painter.draw(app.state.frame,app.state.next,0.5);
  assert(app.painter.visible.length>0);assert(draws.rectangles>0);
  const reason=vm.runInContext('CityLogic.reason',context);
  const red=app.state.query[1].find(r=>app.state.frame.byId.has(r[0]) && r[3]>10 && reason(r[0],app.state.query[1]).code===1);
  assert(red,'The fixed sample should contain red-light evidence');
  await app.select(red[0]);
  const link=document.getElementById('detail').children.find(e=>e.textContent==='Go to the red light');
  assert(link);link.onclick();assert(app.painter.light);
  document.getElementById('car').value='not-a-car';document.getElementById('search').onsubmit({preventDefault(){}});
  assert(document.getElementById('status').textContent.includes('No scheduled car'));
  document.getElementById('longest').onclick();
  document.getElementById('queue').onclick();
  document.getElementById('random').onclick();
  const cached=vm.runInContext('CityData.cache',context);
  app.run.end=302;cached.set('positions-1',[{...app.state.frame,t:302}]);
  await app.seek(300);assert.equal(app.state.next.t,302);
  app.run.end=300;
  await app.seek(299);assert.equal(app.state.frame.t,298);assert.equal(app.state.next.t,300);
  document.getElementById('play').onclick();assert(app.state.playing);
  document.getElementById('time').value='20';document.getElementById('time').oninput();
  assert(!app.state.playing);
  await app.seek(20);const prior=app.painter.camera.scale;
  document.getElementById('plus').onclick();assert(app.painter.camera.scale>prior);
  const rows=Array.from({length:6000},(_,id)=>({id,lane:0,x:35000+(id%100)*7,
    y:24000+Math.floor(id/100)*7,angle:0,speed:8,wait:0,loss:0,routeIndex:0,epoch:0}));
  const synthetic={t:99999,rows,byId:new Map(rows.map(r=>[r.id,r]))};
  app.painter.camera={x:35350,y:24210,scale:0.5};app.painter.selected=null;app.painter.route=null;
  const before=draws.rectangles;app.painter.draw(synthetic,null,0);
  assert.equal(app.painter.visible.length,6000);assert(draws.rectangles-before>=6000);
  console.log('VERIFIED Node page logic at',width,'px: local scripts, selection, routes, time, controls and canvas commands pass');
}
(async()=>{for(const width of [1280,390])await exercise(width);})().catch(error=>{console.error(error);process.exitCode=1;});
