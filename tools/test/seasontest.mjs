// Weather stays outdoors: no snow cover, no snowflakes and no falling leaves inside the house.
// usage: node seasontest.mjs <tag> [page] [shots=1]
//   Measures, with cameras boxed into the indoor volume of each storey:
//   - snow cover: pixels that change between uSnow 0 and 1 on indoor surfaces (must be 0), and outdoors (must be many)
//   - snowflakes drawn inside the rooms (must be 0), and in an equal box in the garden (must be some)
//   - falling leaves simulated for a few minutes in three winds: leaves inside the house volume (must be 0)
import { chromium } from 'playwright-core';
const [tag = 'new', page = 'test.html', shots = '1'] = process.argv.slice(2);
const b = await chromium.launch({executablePath:'/opt/pw-browsers/chromium', args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const p = await (await b.newContext({viewport:{width:900,height:720}})).newPage();
let errs = 0; p.on('pageerror',e=>{ errs++; console.log('PAGEERR '+e.stack); }); p.on('console',m=>{ if (m.type()==='error' && !m.text().includes('404')){ errs++; console.log('ERR', m.text().slice(0,300)); } });
await p.goto('http://localhost:8765/'+page, {timeout:240000, waitUntil:'domcontentloaded'});
await p.waitForFunction(()=>window.__T && window.__T.frames >= 3, null, {timeout:300000});
const frames = (n)=>p.evaluate((n)=>new Promise(r=>{ let k=0; const f=()=>{ if (++k>=n) r(); else requestAnimationFrame(f); }; requestAnimationFrame(f); }), n);
let failed = 0; const ok = (name, cond, info='')=>{ if (!cond) failed++; console.log((cond?'ok   ':'FAIL ')+name+(info?'  '+info:'')); };
await p.evaluate(()=>{ window.__freezeT = 1e6; document.querySelector('[data-q=standard]').click(); for (const k of ['dog','cat','swimmer']){ const c = document.querySelector('[data-layer='+k+']'); if (c && c.checked){ c.checked = false; c.dispatchEvent(new Event('change')); } }
  const tt = document.getElementById('toggleTools'); if (tt.getAttribute('aria-expanded') === 'true') tt.click(); });

const sel = (id, v)=>p.evaluate(([id, v])=>{ const el = document.querySelector(id); el.value = v; el.dispatchEvent(new Event('change')); }, [id, v]);
// ---------- winter
await p.selectOption('#seasonSel','winter'); await frames(3);
await p.evaluate(()=>{ __d.snow.cover = 1; __d.snow.level = 1; __d.controls.target.set(7, 1, 4.4); __d.persp.position.set(-6, 12, 20); __d.controls.update(); }); await frames(4); await p.waitForTimeout(1800); await frames(3);   // (the sweep that gives new materials their snow runs every 1.5 s)
const snowRes = await p.evaluate(()=>{
  const r = __d.renderer, sc = __d.scene, gl = r.getContext(), Ortho = __d.ortho.constructor;
  const W = gl.drawingBufferWidth, H = gl.drawingBufferHeight;
  const grab = (cam)=>{ r.setRenderTarget(null); r.render(sc, cam); const px = new Uint8Array(W*H*4); gl.readPixels(0,0,W,H,gl.RGBA,gl.UNSIGNED_BYTE,px); return px; };
  const edgeDist = (x, z, poly)=>{ let d = 1e9; for (let i=0;i<poly.length;i++){ const a = poly[i], c = poly[(i+1)%poly.length], vx = c[0]-a[0], vz = c[1]-a[1], t = Math.max(0, Math.min(1, ((x-a[0])*vx + (z-a[1])*vz)/(vx*vx+vz*vz))); d = Math.min(d, Math.hypot(x-a[0]-t*vx, z-a[1]-t*vz)); } return d; };
  // a camera looking straight down, boxed between two heights over the whole house: what it sees is what a snowflake could land on in that storey
  const storey = (poly, yTop, depth)=>{ const cx = 7.75, cz = 4.4, SW = 17, SH = 10.4, cam = new Ortho(-SW/2, SW/2, SH/2, -SH/2, .01, depth);
    cam.position.set(cx, yTop, cz); cam.up.set(0, 0, -1); cam.lookAt(cx, 0, cz); cam.updateMatrixWorld(); cam.updateProjectionMatrix();
    __snowU.uSnow.value = 0; const a = grab(cam); __snowU.uSnow.value = 1; const c = grab(cam);
    let inPx = 0, inDiff = 0, outPx = 0, outDiff = 0;
    for (let j=0;j<H;j++) for (let i=0;i<W;i++){ const x = cx + ((i+.5)/W - .5)*SW, z = cz - ((j+.5)/H - .5)*SH, k = (j*W+i)*4;
      const d = Math.max(Math.abs(a[k]-c[k]), Math.abs(a[k+1]-c[k+1]), Math.abs(a[k+2]-c[k+2])) > 8, ins = __pip([x,z], poly), ed = edgeDist(x, z, poly);
      if (ins && ed > .55){ inPx++; if (d) inDiff++; } else if (!ins && ed > .1){ outPx++; if (d) outDiff++; } }
    return {inPx, inDiff, outPx, outDiff}; };
  const vis = (on)=>{ for (const k of ['roof','pv']) if (sc.getObjectByName(k)) sc.getObjectByName(k).visible = on; };
  const gf = storey(__GF, 2.55, 2.75), uf = storey(__UF, 6.2, 2.95);
  // the roof from above: snow has to stay there
  const roofCam = new Ortho(-8.5, 8.5, 5.2, -5.2, .01, 6); roofCam.position.set(7.75, 12, 4.4); roofCam.up.set(0,0,-1); roofCam.lookAt(7.75, 0, 4.4); roofCam.updateMatrixWorld(); roofCam.updateProjectionMatrix();
  __snowU.uSnow.value = 0; const ra = grab(roofCam); __snowU.uSnow.value = 1; const rb = grab(roofCam); let roofDiff = 0, roofPx = 0;
  for (let k=0;k<ra.length;k+=4){ roofPx++; if (Math.max(Math.abs(ra[k]-rb[k]), Math.abs(ra[k+1]-rb[k+1]), Math.abs(ra[k+2]-rb[k+2])) > 8) roofDiff++; }
  // flakes only, in boxes: inside each storey, and the same box out in the garden
  const keep = sc.children.map(c=>c.visible), bg = sc.background, fl = __d.flakes; sc.children.forEach(c=>c.visible = c===fl); sc.background = null; r.setClearColor(0x000000, 1);
  fl.visible = true; fl.material.uniforms.uAlpha.value = 1;
  const box = (x0, y, z, len)=>{ const cam = new Ortho(-1.5, 1.5, 1.15, -1.15, 6, 6+len); cam.position.set(x0-6, y, z); cam.lookAt(x0+len, y, z); cam.updateMatrixWorld(); cam.updateProjectionMatrix();
    let lit = 0; for (let n=0;n<24;n++){ fl.material.uniforms.uTime.value = 3 + n*4.37; const px = grab(cam); for (let k=0;k<px.length;k+=4) if (px[k] > 24) lit++; } return lit; };
  const flakes = {gf:box(.45, 1.4, 1.95, 12.5), gf2:box(3, 1.4, 6.9, 12), uf:box(.45, 4.95, 1.9, 12.5), uf2:box(3, 4.95, 6.9, 12), garden:box(-16, 1.4, 4, 12.5), aboveRoof:box(.45, 8.2, 1.95, 12.5)};
  sc.children.forEach((c,i)=>c.visible = keep[i]); sc.background = bg; __snowU.uSnow.value = 1;
  return {gf, uf, roofPx, roofDiff, flakes};
});
console.log('snow', JSON.stringify(snowRes));
ok('no snow cover on ground-floor surfaces', snowRes.gf.inDiff === 0, `${snowRes.gf.inDiff} of ${snowRes.gf.inPx} indoor pixels whiten`);
ok('no snow cover on upper-floor surfaces', snowRes.uf.inDiff === 0, `${snowRes.uf.inDiff} of ${snowRes.uf.inPx} indoor pixels whiten`);
ok('snow still settles around the house', snowRes.gf.outDiff > 2000, `${snowRes.gf.outDiff} of ${snowRes.gf.outPx} outdoor pixels`);
ok('snow still settles beside the upper floor (lower roof, loggia)', snowRes.uf.outDiff > 500, `${snowRes.uf.outDiff} of ${snowRes.uf.outPx}`);
ok('snow still settles on the roof', snowRes.roofDiff > snowRes.roofPx*.3, `${snowRes.roofDiff} of ${snowRes.roofPx} pixels`);
ok('no flakes in the ground-floor rooms', snowRes.flakes.gf === 0 && snowRes.flakes.gf2 === 0, `${snowRes.flakes.gf} + ${snowRes.flakes.gf2} lit pixels`);
ok('no flakes in the upper-floor rooms', snowRes.flakes.uf === 0 && snowRes.flakes.uf2 === 0, `${snowRes.flakes.uf} + ${snowRes.flakes.uf2} lit pixels`);
ok('flakes still fall in the garden and over the roof', snowRes.flakes.garden > 200 && snowRes.flakes.aboveRoof > 200, `${snowRes.flakes.garden} / ${snowRes.flakes.aboveRoof} lit pixels`);

// with the roof taken off (cut-away), no flake is drawn anywhere over the house
{ await sel('#cutSel', 'gf'); await frames(3);
  const r = await p.evaluate(()=>{ const r = __d.renderer, sc = __d.scene, gl = r.getContext(), Ortho = __d.ortho.constructor, W = gl.drawingBufferWidth, H = gl.drawingBufferHeight, fl = __d.flakes;
    const keep = sc.children.map(c=>c.visible), bg = sc.background; sc.children.forEach(c=>c.visible = c===fl); sc.background = null; r.setClearColor(0x000000, 1); fl.visible = true; fl.material.uniforms.uAlpha.value = 1;
    const box = (x0, y, z, len)=>{ const cam = new Ortho(-1.5, 1.5, 1.15, -1.15, 6, 6+len); cam.position.set(x0-6, y, z); cam.lookAt(x0+len, y, z); cam.updateMatrixWorld(); cam.updateProjectionMatrix();
      let lit = 0; for (let n=0;n<24;n++){ fl.material.uniforms.uTime.value = 3 + n*4.37; r.setRenderTarget(null); r.render(sc, cam); const px = new Uint8Array(W*H*4); gl.readPixels(0,0,W,H,gl.RGBA,gl.UNSIGNED_BYTE,px); for (let k=0;k<px.length;k+=4) if (px[k] > 24) lit++; } return lit; };
    const out = {roofOff:fl.material.uniforms.uRoofOff ? fl.material.uniforms.uRoofOff.value : null, over:box(.45, 8.2, 1.95, 12.5), high:box(3, 14, 6.9, 12), garden:box(-16, 1.4, 4, 12.5)};
    sc.children.forEach((c,i)=>c.visible = keep[i]); sc.background = bg; return out; });
  ok('cut-away: no flakes over the open house', r.over === 0 && r.high === 0 && r.garden > 200, JSON.stringify(r));
  await sel('#cutSel', 'all'); await frames(2); }
const shoot = async (name)=>{ if (shots !== '1') return; await frames(3); await p.evaluate(()=>window.__settle()); await frames(4); await p.screenshot({path:`season_${tag}_${name}.png`, timeout:120000}); };
const roomShot = async (name, room, yaw, pitch)=>{ await sel('#viewSel', 'room:'+room); await frames(2); if (yaw !== undefined) await p.evaluate(([y, pi])=>{ __d.walk.yaw = y; __d.walk.pitch = pi; }, [yaw, pitch]); await shoot(name); };
const cutShot = async (name, cut)=>{ await sel('#viewSel', 'aerial'); await sel('#cutSel', cut); await p.evaluate(()=>{ __d.persp.position.set(7.7, 19, 12); __d.controls.target.set(7.7, 1.5, 4.2); __d.controls.update(); }); await shoot(name); await sel('#cutSel', 'all'); };
if (shots === '1'){
  await p.addStyleTag({content:'#app > *:not(#view){display:none !important}'});
  await p.evaluate(()=>{ __d.snow.cover = 1; });
  await roomShot('winter_living', '1.05', undefined, undefined); await roomShot('winter_living_down', '1.05', 2.2, -.75); await roomShot('winter_upper', '2.06', undefined, undefined);
  await cutShot('winter_cut_gf', 'gf'); await cutShot('winter_cut_uf', 'uf');
  await p.evaluate(()=>{ __d.persp.position.set(-9, 9, 16); __d.controls.target.set(6, 3, 4.4); __d.controls.update(); }); await shoot('winter_outside');
}

// ---------- autumn
await sel('#viewSel', 'aerial'); await sel('#seasonSel','autumn'); await frames(3);
const leafRes = await p.evaluate(()=>{
  __d.fall.level = 1; const out = {};
  const inside = (L)=> (__pip([L.x,L.z], __UF) && L.y < 6.5) || (__pip([L.x,L.z], __GF) && L.y < 3.25);
  const wind = document.getElementById('s-wind'); let t = 50;
  for (const [w, tx, tz] of [[0, 7, 4.4], [.5, 2, 4], [1, -3, 5], [.3, 12, 6]]){ wind.value = w; wind.oninput();
    __d.controls.target.set(tx, 1, tz); let worst = 0, sum = 0, alive = 0, onRoof = 0, steps = 0;
    for (let i=0;i<5400;i++){ __updLeaves(1/30, t); t += 1/30;
      if (i % 3 === 0){ let n = 0, a = 0, rf = 0; for (const L of __LP){ if (!L.mode) continue; a++; if (inside(L)) n++; else if (L.mode===3 && L.y > 3) rf++; } worst = Math.max(worst, n); sum += n; alive += a; onRoof += rf; steps++; } }
    out['wind'+w] = {worst, meanInside:+(sum/steps).toFixed(2), meanAlive:+(alive/steps).toFixed(0), meanOnRoof:+(onRoof/steps).toFixed(1)}; }
  // a burst thrown up right beside the garden wall of the living room must not go through it
  return out;
});
console.log('leaves', JSON.stringify(leafRes));
for (const [k, v] of Object.entries(leafRes)) ok(`no falling leaves inside the house (${k})`, v.worst === 0, `worst ${v.worst}, mean ${v.meanInside} of ${v.meanAlive} in the air; ${v.meanOnRoof} resting on the roofs`);
ok('leaves still fall', Object.values(leafRes).every(v=>v.meanAlive > 100));
// litter and piles
const lit = await p.evaluate(()=>{ const li = __d.litter; if (!li) return null; const m = new (__d.persp.matrix.constructor)(); let n = 0;
  for (let i=0;i<li.userData.total;i++){ li.getMatrixAt(i, m); const x = m.elements[12], y = m.elements[13], z = m.elements[14]; if ((__pip([x,z], __UF) && y < 6.5) || (__pip([x,z], __GF) && y < 3.25)) n++; } return {total:li.userData.total, inside:n}; });
ok('no leaf litter inside the house', lit && lit.inside === 0, JSON.stringify(lit));
{ const count = ()=>p.evaluate(()=>{ let t = 900; __d.controls.target.set(7, 1, 4.4); for (let i=0;i<900;i++){ __updLeaves(1/30, t); t += 1/30; }
    const fl = __d.flyLeaves, m = new (__d.persp.matrix.constructor)(); let over = 0, shown = 0;
    for (let i=0;i<fl.count;i++){ fl.getMatrixAt(i, m); const e = m.elements; if (Math.hypot(e[0], e[1], e[2]) < 1e-4) continue; shown++; if (__pip([e[12], e[14]], __GF)) over++; } return {shown, over}; });
  const a = await count(); await sel('#cutSel', 'uf'); await frames(2); const c = await count(); await sel('#cutSel', 'all'); await frames(2);
  ok('leaves do rest on the roof', a.over > 0, JSON.stringify(a)); ok('cut-away: no leaves over the open house', c.over === 0 && c.shown > 100, JSON.stringify(c)); }
if (shots === '1'){
  await p.evaluate(()=>{ __d.fall.cover = 1; const w = document.getElementById('s-wind'); w.value = .5; w.oninput(); __d.controls.target.set(7, 1, 4.4); let t = 500; for (let i=0;i<1500;i++){ __updLeaves(1/30, t); t += 1/30; } });
  await roomShot('autumn_living', '1.05', undefined, undefined); await roomShot('autumn_upper', '2.06', undefined, undefined);
  await cutShot('autumn_cut_gf', 'gf'); await cutShot('autumn_cut_uf', 'uf');
  await p.evaluate(()=>{ __d.persp.position.set(-9, 9, 16); __d.controls.target.set(6, 3, 4.4); __d.controls.update(); }); await shoot('autumn_outside');
}
const glErr = await p.evaluate(()=>__d.renderer.getContext().getError());
ok('no GL or page errors', glErr === 0 && errs === 0, `gl ${glErr}, page ${errs}`);
console.log(`${tag}: failed ${failed}`);
await b.close();
