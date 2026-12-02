// A design saved before this version must gain the new built-in objects when it is opened, and keep everything else.
import { chromium } from 'playwright-core';
import fs from 'fs';
const saved = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const b = await chromium.launch({executablePath:'/opt/pw-browsers/chromium', args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const p = await (await b.newContext({viewport:{width:640,height:400}})).newPage(); let errors = 0;
p.on('pageerror',e=>{ errors++; console.log('PAGEERR '+e.stack); });
await p.goto('http://localhost:8765/test.html', {timeout:240000, waitUntil:'domcontentloaded'});
await p.waitForFunction(()=>window.__T && window.__T.frames >= 3, null, {timeout:300000});
const r = await p.evaluate((saved)=>{ const before = saved.objects.map(o=>o.id), m = window.__mig(JSON.parse(JSON.stringify(saved))), after = m.objects.map(o=>o.id);
  const same = saved.objects.filter(o=>!o.id.startsWith('f-')).every(o=>{ const q = m.objects.find(x=>x.id===o.id); return q && q.x===o.x && q.y===o.y && JSON.stringify(q.p)===JSON.stringify(o.p); });
  const pv = (()=>{ let n = 0; __d.scene.traverse(o=>{ if (o.isMesh && o.material && o.material.userData && o.material.userData.part === 'Solar module' && o.visible) n++; }); return n; })();
  return {dvBefore:saved.dv, dvAfter:m.dv, nBefore:before.length, nAfter:after.length, added:after.filter(id=>!before.includes(id)).filter(id=>/^(manhole|rbed|pathBench)/.test(id)), gardenSame:same,
    liveHas:['manhole1','manhole2','manhole3','rbed1','rbed4','pathBench'].map(id=>!!__d.meshById.get(id)), pvMeshes:pv, pvLayer:document.querySelector('[data-layer=pv]').checked}; }, saved);
console.log(JSON.stringify(r)); console.log('errors', errors);
await b.close();
