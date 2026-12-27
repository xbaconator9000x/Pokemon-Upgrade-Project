// The picture at the top: how far the upgrade has got. A walk from the old house to the lab with the cartridge, or, once a game is picked,
// the game's own player going from town to town, into one Pokemon Centre after the other (scene.js reads them out of the game).
'use strict';
const Route = (() => {
  const c = document.getElementById('route'), g = c.getContext('2d'), W = 240, H = 104, LONG = 760, PATH = 66;
  const P = { O: '#283040', S: '#f8c8a0', s: '#d89878', H: '#783828', B: '#e06030', b: '#a83818', J: '#3090a0', j: '#206078', D: '#485890', d: '#303c68', W: '#f8f8f8', F: '#c03838', C: '#b0b8c0', c: '#788490', Y: '#f8d030', K: '#283040' };
  const walk = [[
    '....OOOOOO....', '...OBBBBBBO...', '..OBBBBBBBBO..', '..ObBBBBBBBBO.', '..OHbbbbbbOOO.', '..OHHSSSSSSO..', '..OHSSSKSSKO..', '..OHSSSKSSKO..', '...OSSSSSSO...', '..OOJWWWJOO...', '.OcCOJJJJJjO..',
    '.OCYCOJJJJJO..', '.OCYCOJJjSSO..', '.OCCCOJJjSSO..', '..OOOJJJJJO...', '...ODDDDDO....', '...ODDODDO....', '...ODdODdO....', '...OFFOFFO....', '....OO.OO.....'], [
    '..............', '....OOOOOO....', '...OBBBBBBO...', '..OBBBBBBBBO..', '..ObBBBBBBBBO.', '..OHbbbbbbOOO.', '..OHHSSSSSSO..', '..OHSSSKSSKO..', '..OHSSSKSSKO..', '...OSSSSSSO...', '..OOJWWWJOO...', '.OcCOJJJJJjO..',
    '.OCYCOJJSSJO..', '.OCYCOJJSSJO..', '.OCCCOJJJJO...', '..OOODDDDDDO..', '..ODDDOODDDO..', '.OFFdO..OdFFO.', '.OFFO....OFFO.', '..OO......OO..']];
  const tree = ['.....OOOOOO.....', '...OOGGGGGGOO...', '..OGGLLGGGGGGO..', '.OGGLLLGGGGGgGO.', '.OGGLLGGGGGGgGO.', 'OGGGGGGGGGGGggGO', 'OGgGGGGGGGGgggGO', 'OGggGGGGGggggGGO', '.OGggggggggggGO.', '.OOGGggggggGGOO.', '..OOOGGggGGOOO..', '....OOTTTTOO....', '.....OTtTTO.....', '.....OTtTTO.....', '....OOOOOOOO....'];
  Object.assign(P, { G: '#389050', g: '#28704a', L: '#70c860', T: '#a07040', t: '#785030' });
  const stops = [{ at: 0 }, { at: .16 }, { at: .33 }, { at: .53 }, { at: .97 }];
  let goal = 0, x = 0, mood = 'idle', frame = 0, last = 0, still = matchMedia('(prefers-reduced-motion: reduce)').matches;

  function sprite(rows, px, py, flip) {
    px = Math.round(px); py = Math.round(py);
    rows.forEach((r, y) => { for (let i = 0; i < r.length; i++) { const k = r[flip ? r.length - 1 - i : i]; if (k !== '.') { g.fillStyle = P[k]; g.fillRect(px + i, py + y, 1, 1); } } });
  }
  const box = (col, a, b, w, h) => { g.fillStyle = col; g.fillRect(Math.round(a), b, w, h); };

  function house(a, b) {
    box('#283040', a, b + 14, 58, 32); box('#e8dcc0', a + 1, b + 15, 56, 30); box('#c8b898', a + 1, b + 41, 56, 4);
    for (let i = 0; i < 16; i++) box(i % 4 === 3 ? '#883028' : '#b84838', a - 4 + i / 2, b + 15 - i, 66 - i, 1);
    box('#283040', a - 5, b + 16, 68, 1); box('#283040', a + 4, b - 1, 50, 1);
    box('#283040', a + 24, b + 26, 12, 20); box('#805030', a + 25, b + 27, 10, 18); box('#f8d030', a + 32, b + 36, 2, 2);
    for (const w of [8, 42]) { box('#283040', a + w, b + 24, 11, 11); box('#90d0e8', a + w + 1, b + 25, 9, 9); box('#d8f0f8', a + w + 1, b + 25, 4, 4); }
  }
  function lab(a, b, lit) {
    box('#283040', a, b, 88, 50); box('#d8e0e8', a + 1, b + 1, 86, 48); box('#a8b4c0', a + 1, b + 45, 86, 4);
    box('#3888b8', a + 1, b + 1, 86, 9); box('#286890', a + 1, b + 8, 86, 2);
    box('#283040', a + 60, b - 14, 2, 14); box('#283040', a + 54, b - 14, 14, 2); box(lit ? '#f8d030' : '#a8b4c0', a + 59, b - 18, 4, 4);
    for (const w of [8, 24, 62]) { box('#283040', a + w, b + 16, 13, 12); box(lit ? '#f8e888' : '#486078', a + w + 1, b + 17, 11, 10); box(lit ? '#f8f8d8' : '#587088', a + w + 1, b + 17, 4, 4); }
    box('#283040', a + 42, b + 24, 16, 26); box(lit ? '#f8e888' : '#90b8c8', a + 43, b + 25, 6, 24); box(lit ? '#f8e888' : '#90b8c8', a + 51, b + 25, 6, 24);
  }
  function sign(a, b, passed) {
    box('#785030', a + 6, b + 9, 3, 8); box('#283040', a, b, 15, 10); box(passed ? '#f8d030' : '#d8b080', a + 1, b + 1, 13, 8);
    if (passed) { box('#283040', a + 4, b + 5, 2, 2); box('#283040', a + 6, b + 6, 2, 2); box('#283040', a + 8, b + 4, 2, 2); box('#283040', a + 10, b + 2, 2, 2); } else { box('#987048', a + 3, b + 3, 9, 1); box('#987048', a + 3, b + 6, 7, 1); }
  }

  function draw(t) {
    const START = 62, END = LONG - 90, px = START + x * (END - START), cam = Math.max(0, Math.min(LONG - W, px - 96));
    box('#78c060', 0, 0, W, H);
    for (let i = Math.floor(cam / 16) - 1; i < (cam + W) / 16 + 1; i++) for (let j = 0; j < 7; j++) if ((i * 7 + j * 5) % 4 === 0) { const a = i * 16 - cam + (j * 5) % 9, b = j * 16 + 4; box('#60a850', a, b, 1, 2); box('#60a850', a + 1, b + 2, 1, 1); box('#60a850', a + 2, b, 1, 2); }
    box('#d8b878', -1, PATH, W + 2, 22); box('#e8d098', -1, PATH + 2, W + 2, 17); box('#b89058', -1, PATH + 21, W + 2, 1);
    for (let i = Math.floor(cam / 23) - 1; i < (cam + W) / 23 + 1; i++) box('#d0b070', i * 23 - cam, PATH + 5 + (i * 7) % 11, 3, 1);
    for (let i = 0; i < 50; i++) { const a = i * 16 - cam; if (a > -20 && a < W + 4 && !(i < 6) && i < 40) sprite(tree, a, (i % 2) * 3 + 1); }
    for (let i = 0; i < 50; i += 1) { const a = i * 16 - cam + 8; if (a > -20 && a < W + 4 && i % 7 < 4) sprite(tree, a, 91 + (i % 2) * 2); }
    house(8 - cam, 16); lab(LONG - 104 - cam, 14, mood === 'done');
    stops.slice(1).forEach(s => sign(START + s.at * (END - START) + 4 - cam, PATH - 20, x > s.at));
    if (mood === 'done' && x > .995) return;
    const moving = Math.abs(goal - x) > .0005, f = moving && !still ? Math.floor(t / 170) % 2 : 0;
    box('rgba(64,72,40,.35)', px - cam + 3, PATH + 15, 10, 2);
    sprite(walk[f], px - cam, PATH - 4 + (f ? 0 : 0));
  }
  // ---- the picked game's towns: he walks whole steps like in the game, and stands and waits in between
  const STEP = 16, SPEED = 60 / 1000, FADE = 260;
  let world = null, step = 0, way = 0, fade = 0;                                 // step: how far he is, in blocks from the first town on
  const canvas = (w, h, pixels) => { const e = document.createElement('canvas'); e.width = w; e.height = h; e.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(pixels.buffer, pixels.byteOffset, pixels.byteLength), w, h), 0, 0); return e; };
  function enter(found) {
    const look = l => l.pics || (l.pics = l.frames.map(f => canvas(l.w, l.h, f)));
    let n = 0;
    const towns = found.towns.map(o => { const t = { ...o, from: n, below: canvas(o.w, o.h, o.below), above: canvas(o.w, o.h, o.above) }; n += o.path.length; t.people.forEach(p => look(p.look)); return t; });
    look(found.player);
    world = { player: found.player, towns, last: n - 1 }; step = way = fade = 0;
  }
  // frames: standing down, up, left, then two steps each; right is left the other way round
  function person(look, dir, foot, a, b) {
    const side = dir === 3 ? 2 : dir, pics = look.pics, f = foot ? 3 + side * 2 + foot - 1 : side, pic = pics[f] || pics[side] || pics[0];
    a = Math.round(a) + 8 - look.w / 2; b = Math.round(b) + 16 - look.h;
    if (dir !== 3) return g.drawImage(pic, a, b);
    g.save(); g.translate(a + look.w, b); g.scale(-1, 1); g.drawImage(pic, 0, 0); g.restore();
  }
  function drawWorld() {
    let town = world.towns.findLast ? world.towns.findLast(t => t.from <= step) : [...world.towns].reverse().find(t => t.from <= step);
    const at = Math.min(step - town.from, town.path.length - 1), i = Math.floor(at), part = at - i, p = town.path[i], q = town.path[Math.min(i + 1, town.path.length - 1)];
    const px = (p[0] + (q[0] - p[0]) * part) * 16, py = (p[1] + (q[1] - p[1]) * part) * 16, inside = i === town.path.length - 1;
    if (q !== p) way = q[1] > p[1] ? 0 : q[1] < p[1] ? 1 : q[0] < p[0] ? 2 : 3;
    const see = (c, size, view) => size <= view ? Math.round((size - view) / 2) : Math.max(0, Math.min(size - view, Math.round(c)));
    const cx = see(px + 8 - W / 2, town.w, W), cy = see(py - H / 2, town.h, H);
    g.fillStyle = '#000'; g.fillRect(0, 0, W, H);
    g.drawImage(town.below, -cx, -cy);
    const all = town.people.map(o => ({ y: o.y * 16, draw: () => person(o.look, o.way, 0, o.x * 16 - cx, o.y * 16 - cy) }));
    if (!inside) all.push({ y: py, draw: () => person(world.player, way, part > .1 && part < .6 ? 1 + i % 2 : 0, px - cx, py - cy) });
    all.sort((x, y) => x.y - y.y).forEach(o => o.draw());
    g.drawImage(town.above, -cx, -cy);
    if (fade > 0) { g.fillStyle = `rgba(0,0,0,${1 - Math.abs(fade / FADE - 1)})`; g.fillRect(0, 0, W, H); }
  }
  function walkOn(dt) {
    const want = mood === 'idle' ? 0 : mood === 'done' ? world.last : Math.min(world.last - 1, Math.floor(goal / .97 * world.last));
    if (want < step - 1) { step = 0; fade = 0; }
    if (fade > 0) { const before = fade; fade -= dt; if (before > FADE && fade <= FADE) step = Math.floor(step) + 1; return; }
    const here = Math.floor(step);
    if (step >= want) return;
    if (want - step > 60) { step = want - 30; return; }                             // carried on after a break: no need to walk all that again
    if (world.towns.some(t => t.from === here + 1)) { step = here; fade = FADE * 2; return; }          // he went in: the next town
    step = still ? here + 1 : Math.min(want, Math.min(here + 1, step + SPEED * dt / STEP));
    if (world.towns.some(t => t.from === here + 1)) step = here;
  }
  function tick(t) {
    if (t - last > 33) {
      const far = goal - x, dt = Math.min(200, t - last);
      last = t;
      if (world) { walkOn(dt); drawWorld(); requestAnimationFrame(tick); return; }
      const pace = Math.max(Math.abs(far) * .0009, .00003) * dt;
      x = Math.abs(far) <= pace ? goal : x + Math.sign(far) * pace;
      draw(t); frame++;
    }
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
  return { town(found) { world = null; if (found) enter(found); }, go(part) { goal = Math.max(0, Math.min(1, part)); }, mood(m) { mood = m; if (m === 'idle') { goal = x = 0; } if (m === 'done') goal = 1; }, stops };
})();
