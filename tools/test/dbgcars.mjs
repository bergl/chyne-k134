import { chromium } from 'playwright-core';
const b = await chromium.launch({executablePath:'/opt/pw-browsers/chromium', args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const p = await (await b.newContext({viewport:{width:800,height:500}})).newPage();
p.on('pageerror',e=>console.log('PAGEERR '+e.stack));
await p.goto('http://localhost:8765/test.html', {timeout:240000, waitUntil:'domcontentloaded'});
await p.waitForFunction(()=>window.__vc && window.__vc.st.ready, null, {timeout:300000});
const frames = (n)=>p.evaluate((n)=>new Promise(r=>{ let k=0; const f=()=>{ if (++k>=n) r(); else requestAnimationFrame(f); }; requestAnimationFrame(f); }), n);
for (const v of [{pos:[-30,27,36], tgt:[-8,0,4]}, {pos:[-260,120,240], tgt:[-40,0,-30]}, {pos:[36,4.5,14], tgt:[12,3,3]}]){
  await p.evaluate((v)=>{ __d.persp.position.set(...v.pos); __d.controls.target.set(...v.tgt); __d.controls.update(); }, v);
  for (const on of [true, false]){
    await p.evaluate((on)=>{ window.__vc.group.visible = on; }, on); await frames(10);
    console.log(JSON.stringify(v.pos), on, JSON.stringify(await p.evaluate(()=>({calls:window.__T.calls, tris:window.__T.tris, st:window.__vc.st}))));
  }
}
await b.close();
