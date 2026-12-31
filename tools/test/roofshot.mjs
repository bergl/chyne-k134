// Screenshots of the roof from above (and at an angle), to compare with the satellite photo.  usage: node roofshot.mjs <tag> [page]
import { chromium } from 'playwright-core';
const [tag = 'roof', page = 'test.html'] = process.argv.slice(2);
const b = await chromium.launch({executablePath:'/opt/pw-browsers/chromium', args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const p = await (await b.newContext({viewport:{width:900,height:900}})).newPage();
const sel = (q, v)=>p.evaluate(([q, v])=>{ const s = document.querySelector(q); s.value = v; s.dispatchEvent(new Event('change', {bubbles:true})); }, [q, v]);   // the selects live in the View pop-up
p.on('pageerror',e=>console.log('PAGEERR '+e.stack)); p.on('console',m=>{ if (m.type()==='error' && !m.text().includes('404')) console.log('ERR', m.text().slice(0,300)); });
await p.goto('http://localhost:8765/'+page, {timeout:240000, waitUntil:'domcontentloaded'});
await p.waitForFunction(()=>window.__T && window.__T.frames >= 3, null, {timeout:300000});
const frames = (n)=>p.evaluate((n)=>new Promise(r=>{ let k=0; const f=()=>{ if (++k>=n) r(); else requestAnimationFrame(f); }; requestAnimationFrame(f); }), n);
await p.evaluate(()=>{ window.__freezeT = 1e6; document.querySelector('[data-q=high]').click(); for (const k of ['dog','cat','swimmer','weather']){ const c = document.querySelector('[data-layer='+k+']'); if (c && c.checked){ c.checked = false; c.dispatchEvent(new Event('change')); } }
  const pv = document.querySelector('[data-layer=pv]'); if (pv && !pv.checked){ pv.checked = true; pv.dispatchEvent(new Event('change')); }
  const tt = document.getElementById('toggleTools'); if (tt.getAttribute('aria-expanded') === 'true') tt.click(); const w = document.getElementById('s-wind'); w.value = 0; w.oninput(); const d = document.getElementById('s-day'); d.value = 172; d.oninput(); const e = document.getElementById('s-time'); e.value = 13; e.oninput(); });
await sel('#seasonSel','summer'); await p.waitForTimeout(1500);
await p.addStyleTag({content:'#app > *:not(#view){display:none !important}'});
const shots = {top:{pos:[7.7,34,4.5], tgt:[7.7,6,4.4]}, angle:{pos:[-6,17,-9], tgt:[7,6,4.4]}, garden:{pos:[-9,14,13], tgt:[6,6,4.4]}};
for (const [name, v] of Object.entries(shots)){
  await p.evaluate((v)=>{ __d.persp.position.set(...v.pos); __d.controls.target.set(...v.tgt); __d.controls.update(); }, v);
  await frames(3); await p.waitForTimeout(600); await p.evaluate(()=>window.__settle()); await frames(5); await p.evaluate(()=>window.__settle()); await frames(3);
  await p.screenshot({path:`roof_${tag}_${name}.png`, timeout:120000}); }
await b.close();
