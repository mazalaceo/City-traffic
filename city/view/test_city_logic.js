// Real sample data and pure calculations, without a browser.
'use strict';
const assert=require('node:assert/strict'), fs=require('node:fs'),vm=require('node:vm'),zlib=require('node:zlib');
const path=require('node:path'),Logic=require('../micro/viewer/city_logic.js');
const crypto=require('node:crypto');
function read(file) {
  let result;
  vm.runInNewContext(fs.readFileSync(path.join(process.argv[2],file),'utf8'),
    {CityData:{receive:(key,data)=>{result=zlib.gunzipSync(Buffer.from(data,'base64'));}}});
  return result;
}
const data=Logic.decode(read('positions-0.js'));
assert.equal(data[0].t,2);assert.equal(data.at(-1).t,300);assert.equal(data.length,150);
assert(data.some(f=>f.rows.length>0));
const hash=crypto.createHash('sha256');
for(const frame of data) {
  const rows=frame.rows.slice().sort((a,b)=>a.id-b.id),header=Buffer.alloc(8);
  header.writeUInt32LE(frame.t,0);header.writeUInt32LE(rows.length,4);hash.update(header);
  for(const row of rows) {
    const b=Buffer.alloc(26);b.writeUInt16LE(row.id,0);b.writeUInt32LE(row.lane,2);
    b.writeInt32LE(Math.round(row.x*10),6);b.writeInt32LE(Math.round(row.y*10),10);
    for(const [offset,value] of [[14,row.angle*10],[16,row.speed*100],[18,row.wait],
      [20,row.loss*10],[22,row.routeIndex],[24,row.epoch]])b.writeUInt16LE(Math.round(value),offset);
    hash.update(b);
  }
}
assert.equal(hash.digest('hex'),JSON.parse(fs.readFileSync(path.join(process.argv[2],'checks.json'))).rows_sha256);
const a={x:0,y:0,angle:350,epoch:0},b={x:2,y:4,angle:10,epoch:0};
assert.equal(Logic.interpolate(a,b,0.5).angle,360);
assert.equal(Logic.interpolate(a,{...b,epoch:1},0.5),a);
assert.equal(Logic.interpolate(a,{...b,x:1000},0.5),a);
assert.equal(Logic.reason(1,[[1,2,[2],20],[2,1,['light',4,5],20]]).code,1);
assert.equal(Logic.reason(1,[[1,2,[2],20],[2,2,[1],20]]).code,0);
assert.equal(Logic.reason(1,[]).code,0);
assert.equal(Logic.clock(3601),'09:00:01');
assert.deepEqual(Logic.splitPath([[0,0],[10,0]],4,1),[[[0,0],[4,0]],[[4,0],[10,0]]]);
assert.throws(()=>Logic.decode(new Uint8Array([1,2])));
const frame={rows:[{id:0,lane:1,x:0,y:0,speed:0,wait:40},{id:1,lane:1,x:7,y:0,speed:0,wait:20},
  {id:2,lane:1,x:100,y:0,speed:0,wait:80}]};
assert.equal(Logic.queues(frame,[]).length,2);assert.equal(Logic.longest(frame).id,2);
console.log('VERIFIED Node: 150 district frames; interpolation, removals, chains, queues, waits and malformed bytes pass');

const bend={rows:[{id:1,lane:0,x:0,y:5,speed:0},{id:2,lane:0,x:0,y:15,speed:0},{id:3,lane:0,x:10,y:5,speed:0}]};
assert.equal(Logic.queues(bend,[['',0]],[[null,'',[[0,0],[0,30],[10,30],[10,0]],70]]).length,2);

assert.equal(Logic.reason(1,[[1,4,[2],20],[2,1,['light',4,5],20]]).code,1);
