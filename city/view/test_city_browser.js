// Run against the full package or district sample, offline at both widths.
'use strict';
const assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs');
const {pathToFileURL}=require('node:url'),{chromium}=require('playwright');
(async()=>{
  const browser=await chromium.launch({headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
  const results=[];
  try {
    for(const width of [1280,390]) {
      const page=await browser.newPage({viewport:{width,height:844},offline:true,isMobile:width===390,
        hasTouch:width===390,deviceScaleFactor:1});
      const errors=[],requests=[];page.on('pageerror',e=>errors.push(e.message));
      page.on('request',r=>requests.push(r.url()));
      await page.goto(pathToFileURL(path.resolve(process.argv[2],'index.html')).href);
      await page.waitForFunction(()=>window.__cityExplorer && __cityExplorer.firstPicture!==null,{timeout:20000});
      const initial=await page.evaluate(()=>__cityExplorer.firstPicture);
      assert(initial<3000,`First road picture took ${initial} ms at ${width} px`);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
      assert.match(await page.textContent('header'),/UNVALIDATED DIAGNOSTIC SIMULATION - not real traffic/);
      assert.match(await page.textContent('header'),/30 % of the cars.*map not accepted yet/s);
      await page.evaluate(async()=>{
        const a=__cityExplorer;await a.seek(a.run.sample?200:a.run.peak_time);
        const v=a.state.frame.rows[0];await a.select(v.id);
      });
      assert.match(await page.textContent('#detail'),/Planned departure/);
      const measured=await page.evaluate(()=>{
        const a=__cityExplorer,p=a.painter,shape=a.map.junctions.find(j=>j[0].length>=3)[0];
        const x=shape.reduce((s,v)=>s+v[0],0)/shape.length,y=shape.reduce((s,v)=>s+v[1],0)/shape.length;
        p.focus({x,y},true);p.draw(a.state.frame,a.state.next,0);
        const pixel=p.background.getContext('2d').getImageData(Math.round(p.width*p.ratio/2),Math.round(p.height*p.ratio/2),1,1).data;
        return {carPixels:5*p.camera.scale,pixel:Array.from(pixel).slice(0,3),height:document.getElementById('scene').getBoundingClientRect().height,
          available:innerHeight-['header','#intro','#toolbar','#controls','#status','#evidence'].reduce((s,id)=>s+document.querySelector(id).getBoundingClientRect().height,0),
          queues:document.querySelectorAll('#queueList button').length};
      });
      assert(measured.carPixels>=12);assert.notDeepEqual(measured.pixel,[229,236,234]);
      assert(measured.height>=(width===390?280:measured.available-48));assert(measured.queues>0);

      await page.fill('#car','no-such-car');await page.locator('#search button').click();
      assert.match(await page.textContent('#status'),/No scheduled car/);
      await page.locator('#random').click();await page.waitForFunction(()=>__cityExplorer.state.car);
      await page.locator('#longest').click();await page.locator('#queue').click();
      await page.selectOption('#colour','standing');
      await page.locator('#play').click();await page.waitForTimeout(150);await page.locator('#play').click();
      await page.evaluate(async()=>{
        const a=__cityExplorer;
        for(const t of a.run.sample?[2,299,20]:[299,301,601,1801,5398])await a.seek(t);
      });
      assert(!errors.length,errors.join('\n'));
      assert(requests.every(url=>url.startsWith('file:')),'An offline page requested the network');
      // This is a rendering SOFTWARE TEST: 6,000 synthetic moving car rectangles.
      const speed=await page.evaluate(async()=>{
        const a=__cityExplorer,p=a.painter; a.state.playing=false;a.state.following=false;
        const original=a.state.frame,selected=p.selected,route=p.route;
        p.selected=null;p.route=null;
        const rows=Array.from({length:6000},(_,id)=>({id,lane:0,x:35000+(id%100)*7,
          y:24000+Math.floor(id/100)*7,angle:0,speed:8,wait:0,loss:0,routeIndex:0,epoch:0}));
        const f={t:99999,rows,byId:new Map(rows.map(r=>[r.id,r]))};
        p.camera={x:35350,y:24210,scale:0.5};p.backgroundKey='';a.state.frame=f;a.state.next=null;
        p.draw(f,null,0);let start=performance.now(),count=0,previousOffset=0;
        await new Promise(resolve=>{
          function sample(){
            const offset=(performance.now()-start)*0.008;
            for(const row of rows)row.x+=offset-previousOffset;
            previousOffset=offset;count++;
            if(count===90)resolve();else requestAnimationFrame(sample);
          }
          requestAnimationFrame(sample);
        });
        const seconds=(performance.now()-start)/1000,visible=p.visible.length;
        a.state.frame=original;p.selected=selected;p.route=route;
        return {fps:count/seconds,visible};
      });
      assert.equal(speed.visible,6000);assert(speed.fps>=20,`${speed.fps} fps at ${width} px`);
      await page.evaluate(async()=>{const a=__cityExplorer;await a.seek(a.run.sample?200:a.run.peak_time);a.painter.reset();});
      if(process.argv[3]){
        fs.mkdirSync(process.argv[3],{recursive:true});
        await page.screenshot({path:path.join(process.argv[3],`city-${width}.png`),fullPage:true});
      }
      results.push({width,first_picture_ms:Math.round(initial),...speed,errors});await page.close();
    }
    console.log('VERIFIED browser SOFTWARE TEST',JSON.stringify(results));
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
