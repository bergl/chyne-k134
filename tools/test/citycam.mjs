// Views of the surrounding village for review.  usage: node citycam.mjs <tag> [quality=high] [page=test.html] [only]
import { chromium } from 'playwright-core';
import fs from 'fs';
const [tag = 'base', q = 'high', page = 'test.html', ONLY = ''] = process.argv.slice(2);
fs.mkdirSync('city', {recursive:true});
const b = await chromium.launch({executablePath:'/opt/pw-browsers/chromium', args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const p = await (await b.newContext({viewport:{width:1280,height:760}})).newPage();
p.on('pageerror',e=>console.log('PAGEERR '+e.stack)); p.on('console',m=>{ if (m.type()==='error' && !m.text().includes('404')) console.log('ERR', m.text().slice(0,300)); });
const t0 = Date.now();
await p.goto('http://localhost:8765/'+page, {timeout:240000, waitUntil:'domcontentloaded'});
await p.waitForFunction(()=>window.__T && window.__T.frames >= 3, null, {timeout:300000});
console.log('ready', ((Date.now()-t0)/1000).toFixed(1)+'s');
const frames = (n)=>p.evaluate((n)=>new Promise(r=>{ let k=0; const f=()=>{ if (++k>=n) r(); else requestAnimationFrame(f); }; requestAnimationFrame(f); }), n);
const sel = (q, v)=>p.evaluate(([q, v])=>{ const s = document.querySelector(q); s.value = v; s.dispatchEvent(new Event('change', {bubbles:true})); }, [q, v]);
await p.evaluate(([q, TM])=>{ window.__freezeT = 1e6; document.querySelector(`[data-q=${q}]`).click();
  for (const k of ['weather']){ const c = document.querySelector('[data-layer='+k+']'); if (c && c.checked){ c.checked = false; c.dispatchEvent(new Event('change')); } }
  const tt = document.getElementById('toggleTools'); if (tt.getAttribute('aria-expanded') === 'true') tt.click();
  const e = document.getElementById('s-time'); e.value = TM; e.oninput();
}, [q, +(process.env.TIME || 15)]);
await sel('#seasonSel', process.env.SEASON || 'summer'); await p.waitForTimeout(1500);
await p.waitForFunction(()=>!window.__city || window.__city.st.ready, null, {timeout:60000}).catch(()=>console.log('city not ready'));
await p.waitForFunction(()=>!window.__vt || window.__vt.st.ready, null, {timeout:60000}).catch(()=>console.log('trees not ready'));
await p.waitForFunction(()=>!window.__vr || window.__vr.st.ready, null, {timeout:90000}).catch(()=>console.log('roads not ready'));
await p.waitForFunction(()=>!window.__vlife || window.__vlife.st.ready, null, {timeout:120000}).catch(()=>console.log('life not ready'));
if (await p.evaluate(()=>!!window.__vr)) console.log('roads', await p.evaluate(()=>JSON.stringify(window.__vr.st)));
if (await p.evaluate(()=>!!window.__city)) console.log('city', await p.evaluate(()=>JSON.stringify([window.__city.st, window.__vt && window.__vt.st])));
if (process.env.BASE != null) await p.evaluate((b)=>{ const k = 'chyne-k134-garden-v2-gis2'; }, process.env.BASE);
if (process.env.BASE != null){ await p.click('#gislayers'); await p.waitForTimeout(300); await p.evaluate((b)=>document.querySelector(`[data-qb="${b}"]`).click(), process.env.BASE); await p.click('#gislayers'); await p.waitForTimeout(1500); }
const V = [
  ['high',    {pos:[-700,520,700], tgt:[-150,0,-50]}],
  ['north',   {pos:[300,260,-700], tgt:[-100,0,-50]}],
  ['mid',     {pos:[-260,120,240], tgt:[-40,0,-30]}],
  ['estate',  {pos:[120,45,-120], tgt:[0,0,0]}],
  ['street1', {pos:[-100,1.7,-200], tgt:[-60,1.5,-260], rel:1}],
  ['street2', {pos:[40,1.7,-300], tgt:[0,2,-330], rel:1}],
  ['fields',  {pos:[200,25,250], tgt:[-200,0,-300]}],
  ['plot',    {pos:[-30,27,36], tgt:[-8,0,4]}],
  ['pylons',  {pos:[-900,30,180], tgt:[-1010,15,90], rel:1}],
  ['pond',    {pos:[250,40,-150], tgt:[310,0,-243], rel:1}],
  ['road1',   {pos:[27,1.7,-25], tgt:[26.5,1.2,30], rel:1}],
  ['road2',   {pos:[140,2,-333], tgt:[180,1,-297], rel:1}],
  ['xing',    {pos:[-62,6,88], tgt:[-46.9,0,79.2], rel:1}],
  ['park',    {pos:[255,22,-45], tgt:[286,0,-15], rel:1}],
  ['front',   {pos:[36,4.5,14], tgt:[12,3,3]}],
  ['front2',  {pos:[30,1.7,-12], tgt:[24,1.2,20], rel:1}],
  ['house1',  {pos:[-52,3,-82], tgt:[-68.1,3,-99.3], rel:1}],
  ['house2',  {pos:[80,2.5,-128], tgt:[98.7,3,-122.8], rel:1}],
  ['house3',  {pos:[45,6,-170], tgt:[61.6,3,-145.3], rel:1}],
  ['roofs1',  {pos:[168,26,-58], tgt:[193,5,-82], rel:1}],
  ['roofs2',  {pos:[-48,20,-14], tgt:[-72.4,6,-37.7], rel:1}],
  ['roofs3',  {pos:[-150,60,-260], tgt:[-60,0,-160], rel:1}],
  ['carclose',{pos:[27.5,1.6,-22], tgt:[33,0.6,-32], rel:1}],
  ['far1',    {pos:[20,25,40], tgt:[800,10,400], rel:1}],
  ['pitch1',  {pos:[140,14,-440], tgt:[160,0,-418], rel:1}],
  ['stadium', {pos:[150,60,270], tgt:[205,0,345], rel:1}],
  ['tennis',  {pos:[130,20,395], tgt:[160,0,425], rel:1}],
  ['play1',   {pos:[265,6,228], tgt:[277,0,243], rel:1}],
  ['play2',   {pos:[-35,4,8], tgt:[-25.4,0,17.1], rel:1}],
  ['smoke',   {pos:[58,16,-82], tgt:[96,11,-38]}],
  ['birds',   {pos:[300,8,-180], tgt:[420,45,-260], rel:1}],
  ['far2',    {pos:[0,180,0], tgt:[-1500,0,-1200], rel:1}],
  ['far3',    {pos:[60,3,-20], tgt:[900,30,-600], rel:1}],
];
const only = ONLY ? new Set(ONLY.split(',')) : null;
for (const [name, v] of V){ if (only && !only.has(name)) continue;
  if (await p.evaluate(()=>__d.ui.view !== 'aerial')) await sel('#viewSel','aerial');
  await p.evaluate((v)=>{ const P = v.pos.slice(), T = v.tgt.slice(); if (v.rel){ P[1] += __gY(P[0], P[2]); T[1] += __gY(T[0], T[2]); } __d.persp.position.set(...P); __d.controls.target.set(...T); __d.controls.update(); }, v);
  await frames(3); await p.waitForTimeout(900); await frames(2); await p.evaluate(()=>window.__settle()); await frames(4); await p.evaluate(()=>window.__settle()); await frames(3);
  await p.screenshot({path:`city/${tag}_${q}_${name}.png`});
  console.log(name, await p.evaluate(()=>JSON.stringify({nb:window.__nbStats(), calls:window.__T.calls, tris:window.__T.tris, near:window.__vt && window.__vt.st.near})));
}
await b.close();
