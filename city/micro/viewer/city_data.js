// Local scripts work from file://. Keep only nearby time pieces in memory.
'use strict';
const CityData = (() => {
  const cache = new Map(), pending = new Map();
  const sample = new URL(location.href).searchParams.has('sample');
  const root = new URL(sample ? './' : document.body.dataset.source || './', location.href);
  async function receive(key, encoded) {
    try {
      if(pending.has(key))pending.get(key).received=true;
      const bytes = Uint8Array.from(atob(encoded), c => c.charCodeAt(0));
      const value = typeof DecompressionStream==='function' ? new Uint8Array(await new Response(
        new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()) : gunzip(bytes);
      const result = key.startsWith('positions-') ? CityLogic.decode(value) : JSON.parse(new TextDecoder().decode(value));
      if(key==='map')CityLogic.restoreMap(result);
      if(key==='junctions'){
        const roads=Array.from({length:result.surface_roads.length+result.turn_count},()=>[null,'',null,0]);
        CityLogic.restoreMap({roads,shapes:result.surfaces,globalShapes:result.globalShapes});
        result.junctions=result.surface_roads.map((edges,i)=>[roads[i][2],edges]);
        result.turns=roads.slice(result.surface_roads.length).map(r=>r[2]);delete result.surfaces;
      }
      if(key.startsWith('cars-'))for(const car of result){
        if(!car?.route_packed)continue;let n=0,factor=1,previous=0;const route=[];
        for(const b of Uint8Array.from(atob(car.route_packed),c=>c.charCodeAt(0))){n+=(b&127)*factor;if(b&128){factor*=128;continue;}previous+=n%2?-(n+1)/2:n/2;route.push(previous);n=0;factor=1;}
        if(factor!==1)throw new Error('Truncated route');car.route=route;delete car.route_packed;
      }
      cache.set(key, result);
      if (pending.has(key)) pending.get(key).resolve(result);
    } catch (error) {
      if (pending.has(key)) pending.get(key).reject(error);
    }
  }
  function load(key) {
    if (cache.has(key)) return Promise.resolve(cache.get(key));
    if (pending.has(key)) return pending.get(key).promise;
    let resolve, reject;
    const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
    const script = document.createElement('script');
    pending.set(key, { promise, resolve, reject });
    script.src = new URL((sample ? 'city-sample-' : '') + key + '.js', root).href;
    script.onerror = () => reject(new Error('Cannot open ' + key + '.js. Copy the whole recording folder and try again.'));
    script.onload = () => {
      if (!cache.has(key) && !pending.get(key)?.received) reject(new Error('The recording piece is unreadable: ' + key));
      script.remove();
    };
    document.head.appendChild(script);
    promise.then(() => pending.delete(key), () => { pending.delete(key); script.remove(); });
    return promise;
  }
  function retain(chunk) {
    for (const key of cache.keys()) {
      if (/^(positions|reasons)-/.test(key) && Math.abs(Number(key.split('-')[1]) - chunk) > 1) cache.delete(key);
    }
  }
  return { receive, load, retain, cache };
})();
