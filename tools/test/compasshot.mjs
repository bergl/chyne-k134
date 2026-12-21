// Where is the compass? Screenshots of the whole page in the layouts a visitor sees.  usage: node compasshot.mjs <tag> [page]
import { chromium, devices } from 'playwright-core';
const [tag = 'now', page = 'test.html'] = process.argv.slice(2);
const b = await chromium.launch({executablePath:'/opt/pw-browsers/chromium', args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const frames = (p, n)=>p.evaluate((n)=>new Promise(r=>{ let k=0; const f=()=>{ if (++k>=n) r(); else requestAnimationFrame(f); }; requestAnimationFrame(f); }), n);
const box = (p)=>p.evaluate(()=>{ const r = document.getElementById('compass').getBoundingClientRect(); return {x:Math.round(r.x), y:Math.round(r.y), w:Math.round(r.width), right:Math.round(innerWidth - r.right), bottom:Math.round(innerHeight - r.bottom), vw:innerWidth, vh:innerHeight, visible:getComputedStyle(document.getElementById('compass')).display !== 'none',
    // anything along the bottom that overlaps the compass, and buttons that run off the screen
    hits:[...document.querySelectorAll('#walkpad .btn, #photobar .btn')].filter(e=>e.offsetParent).filter(e=>{ const q = e.getBoundingClientRect(); return q.right > r.left && q.left < r.right && q.bottom > r.top && q.top < r.bottom; }).map(e=>e.textContent),
    off:[...document.querySelectorAll('#walkpad .btn, #photobar .btn')].filter(e=>e.offsetParent).filter(e=>{ const q = e.getBoundingClientRect(); return q.left < 0 || q.right > innerWidth || q.bottom > innerHeight; }).map(e=>e.textContent),
    // what is on top at the compass's centre and edges (anything but the compass or the 3D view covers it)
    over:[...new Set([[.5,.5],[.15,.5],[.85,.5],[.5,.15],[.5,.85]].map(([u,v])=>{ const e = document.elementFromPoint(r.left + r.width*u, r.top + r.height*v); if (!e || e.closest('#compass') || e.tagName === 'CANVAS') return null; const t = e.closest('[id]'); return t ? '#'+t.id : e.tagName; }).filter(Boolean))],
    bar:(()=>{ const w = [...document.querySelectorAll('#walkpad, #photobar')].find(e=>e.offsetParent); if (!w) return null; const q = w.getBoundingClientRect(); return {l:Math.round(q.left), r:Math.round(innerWidth-q.right), b:Math.round(innerHeight-q.bottom), h:Math.round(q.height)}; })()}; });
const run = async (name, ctxOpts, steps)=>{
  const ctx = await b.newContext(ctxOpts), p = await ctx.newPage();
  p.on('pageerror', e=>console.log('PAGEERR', e.message));
  await p.goto('http://localhost:8765/'+page, {timeout:240000, waitUntil:'domcontentloaded'});
  await p.waitForFunction(()=>window.__T && window.__T.frames >= 3, null, {timeout:300000});
  await p.evaluate(()=>{ document.querySelector('[data-q=standard]')?.click(); });
  for (const [label, fn] of steps){ if (fn) await fn(p); await frames(p, 3); await p.waitForTimeout(800);
    console.log(name, label, JSON.stringify(await box(p))); await p.screenshot({path:`compass_${tag}_${name}_${label}.png`, timeout:120000}); }
  await ctx.close(); };
const tools = (open)=>async (p)=>{ await p.evaluate((open)=>{ const tt = document.getElementById('toggleTools'); if ((tt.getAttribute('aria-expanded') === 'true') !== open) tt.click(); }, open); };
const photo = async (p)=>{ await p.evaluate(()=>document.getElementById('photo').click()); };
const noPhoto = async (p)=>{ await p.evaluate(()=>document.getElementById('photo-exit').click()); };
const walkIn = async (p)=>{ await p.evaluate(()=>{ const s = document.getElementById('viewSel'); s.value = 'room:1.05'; s.dispatchEvent(new Event('change')); }); };
const aerial = async (p)=>{ await p.evaluate(()=>{ const s = document.getElementById('viewSel'); s.value = 'aerial'; s.dispatchEvent(new Event('change')); }); };
const which = process.env.ONLY ? new Set(process.env.ONLY.split(',')) : null, go = (n, o, st)=>(!which || which.has(n)) ? run(n, o, st) : null;
await go('desktop', {viewport:{width:1280, height:800}}, [['tools-open', tools(true)], ['tools-closed', tools(false)], ['walking', walkIn], ['photo', photo]]);
await go('phone', {...devices['iPhone 13']}, [['default', null], ['tools-open', tools(true)], ['tools-closed', tools(false)], ['walking', walkIn], ['walking-tools', tools(true)], ['walking-again', tools(false)], ['photo', photo], ['photo-tools', tools(true)], ['photo-closed', tools(false)]]);
await go('phone-se', {...devices['iPhone SE']}, [['walking', walkIn], ['photo', photo]]);
await go('phone-360', {...devices['Galaxy S9+'], viewport:{width:320, height:658}}, [['walking', walkIn], ['photo', photo]]);
await go('phone-landscape', {...devices['iPhone 13 landscape']}, [['default', null], ['tools-open', tools(true)], ['walking', walkIn], ['walking-closed', tools(false)]]);
await go('phone-max', {...devices['iPhone 14 Pro Max']}, [['walking', walkIn], ['photo', photo]]);
await b.close();
