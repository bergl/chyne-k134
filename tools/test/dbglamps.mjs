import { chromium } from 'playwright-core';
const b = await chromium.launch({executablePath:'/opt/pw-browsers/chromium', args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const p = await (await b.newContext({viewport:{width:400,height:300}})).newPage();
await p.goto('http://localhost:8765/test.html', {timeout:240000, waitUntil:'domcontentloaded'});
await p.waitForFunction(()=>window.__vl && window.__vl.st.ready, null, {timeout:300000});
await p.waitForTimeout(3000);
console.log(await p.evaluate(()=>{ const g = __vl.group; return JSON.stringify({vis:g.visible, parentVis:g.parent.visible, n:__vl.st.n, night:__vl.uNight.value, kids:g.children.map(c=>c.name + ':' + c.visible + ':' + (c.count ?? c.geometry.attributes.position.count))}); }));
await b.close();
