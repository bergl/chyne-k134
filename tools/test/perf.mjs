// Frame time (SwiftShader, so only relative) per view, with the surroundings on and off.  usage: node perf.mjs [quality=high]
import { chromium } from 'playwright-core';
const [q = 'high'] = process.argv.slice(2);
const b = await chromium.launch({executablePath:'/opt/pw-browsers/chromium', args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const p = await (await b.newContext({viewport:{width:1280,height:760}})).newPage();
p.on('pageerror',e=>console.log('PAGEERR '+e.stack));
await p.goto('http://localhost:8765/test.html', {timeout:240000, waitUntil:'domcontentloaded'});
await p.waitForFunction(()=>window.__T && window.__T.frames >= 3, null, {timeout:300000});
await p.evaluate((q)=>{ window.__freezeT = 1e6; document.querySelector(`[data-q=${q}]`).click(); const tt = document.getElementById('toggleTools'); if (tt.getAttribute('aria-expanded') === 'true') tt.click(); }, q);
await p.waitForFunction(()=>!window.__vt || window.__vt.st.ready, null, {timeout:60000}).catch(()=>{});
await p.waitForTimeout(2000);
const V = [['mid', [-260,120,240], [-40,0,-30]], ['estate', [120,45,-120], [0,0,0]], ['street', [-100,1.7,-200], [-60,1.5,-260], 1], ['plot', [-30,27,36], [-8,0,4]]];
const ms = (n)=>p.evaluate((n)=>new Promise(r=>{ const t = []; let last = 0; const f = (now)=>{ if (last) t.push(now - last); last = now; if (t.length >= n) r(t.sort((a,b)=>a-b)[t.length>>1]); else requestAnimationFrame(f); }; requestAnimationFrame(f); }), n);
for (const [name, pos, tgt, rel] of V){
  await p.evaluate(([pos, tgt, rel])=>{ const P = pos.slice(), T = tgt.slice(); if (rel && window.__gY){ P[1] += __gY(P[0], P[2]); T[1] += __gY(T[0], T[2]); } __d.persp.position.set(...P); __d.controls.target.set(...T); __d.controls.update(); }, [pos, tgt, rel]);
  await p.waitForTimeout(1500); await p.evaluate(()=>window.__settle()); await ms(5);
  const on = await ms(15), info = await p.evaluate(()=>({calls:__T.calls, tris:__T.tris}));
  await p.evaluate(()=>{ window.__d.scene.traverse(o=>{ if (o.name === 'village' || o.name === 'village-trees') o.visible = false; }); });
  await ms(5); const off = await ms(15);
  await p.evaluate(()=>{ window.__d.scene.traverse(o=>{ if (o.name === 'village' || o.name === 'village-trees') o.visible = true; }); });
  console.log(name, 'ms/frame with village', on.toFixed(0), 'without', off.toFixed(0), JSON.stringify(info));
}
await b.close();
