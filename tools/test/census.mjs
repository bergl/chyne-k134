import { chromium } from 'playwright-core';
const b = await chromium.launch({executablePath:'/opt/pw-browsers/chromium', args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const p = await (await b.newContext({viewport:{width:1280,height:760}})).newPage();
await p.goto('http://localhost:8765/test.html', {timeout:240000, waitUntil:'domcontentloaded'});
await p.waitForFunction(()=>window.__T && window.__T.frames >= 3, null, {timeout:300000});
await p.waitForFunction(()=>window.__vx && window.__vx.st.ready, null, {timeout:90000});
await p.evaluate(()=>{ __d.persp.position.set(300,260,-700); __d.controls.target.set(-100,0,-50); __d.controls.update(); });
await p.waitForTimeout(3000);
console.log(await p.evaluate((D)=>{
  const out = {}; const tri = g=>{ const n = g.index ? g.index.count : g.attributes.position.count; const dr = g.drawRange; return Math.min(n, dr.count === Infinity ? n : dr.count)/3; };
  __d.scene.traverseVisible(o=>{ if (!o.isMesh) return; let top = o; const path = []; let q = o; while (q && q !== __d.scene){ path.unshift(q.name || q.type); q = q.parent; }
    const key = path.slice(0, D).join('/') + (o.material && o.material.userData && o.material.userData.part ? '[' + o.material.userData.part + ']' : ''); const n = tri(o.geometry)*(o.isInstancedMesh ? o.count : (o.geometry.isInstancedBufferGeometry ? o.geometry.instanceCount : 1)); out[key] = (out[key] || 0) + n; });
  return JSON.stringify(Object.entries(out).sort((a,b)=>b[1]-a[1]).slice(0, 25).map(([k,v])=>k+':'+Math.round(v/1000)+'k'));
}, +(process.env.DEPTH||2)));
await b.close();
