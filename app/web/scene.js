// Reads a few towns, the people in them and the player out of the game that was picked, for the picture at the top. Nothing of it is kept or sent anywhere.
// Scene.read(bytes) gives { player, towns: [{ name, w, h, below, above, path, people }] }, or null when the game has nothing it can use.
'use strict';
const Scene = (() => {
  // the words of the game's code that hold these tables' addresses: a hack that moves a table has to change them
  const OLD = { groups: 0x5524c, layouts: 0x55194, looks: 0x5f2f4, colours: 0x5f4d8, start: 0x549f8, flowers: 0x3a7660, moves: 0x70155 }, NEW = { groups: 0x55260, layouts: 0x551a8, looks: 0x5f308, colours: 0x5f4ec, start: 0x54a0c, flowers: 0x3a76d0, moves: 0x70169 };
  const red = (n, m, flowers) => ({ groups: 0x53324 + n, layouts: 0x5326c + n, looks: 0x5bc3c + n + m, colours: 0x5bf0c + n + m, start: 0x52e04 + n, flowers, moves: 0x72fc5 + n + m });      // Ruby and Sapphire: revisions 1 and 2 are 32 bytes further
  const PLACES = { BPRE0: OLD, BPGE0: { ...OLD, flowers: 0x3a7640 }, BPRE1: NEW, BPGE1: { ...NEW, flowers: 0x3a76b0 }, BPEE0: { groups: 0x84aa4, layouts: 0x849cc, looks: 0x8e6d8, colours: 0x8e8bc, start: 0x8444c, flowers: 0x510764, moves: 0xa0b21 },
    AXVE0: red(0, 0, 0x376f24), AXVE1: red(0x20, 0, 0x376f3c), AXVE2: red(0x20, 0, 0x376f3c), AXPE0: red(0, 4, 0x376eb4), AXPE1: red(0x20, 4, 0x376ecc), AXPE2: red(0x20, 4, 0x376ecc) };
  const TOWNS = 5, FAR = 34, NEAR = 10, STEPS = [[0, 1], [0, -1], [-1, 0], [1, 0]];          // down, up, left, right

  function read(buffer) {
    const b = new Uint8Array(buffer), v = new DataView(b.buffer, b.byteOffset, b.length), code = String.fromCharCode(...b.subarray(0xAC, 0xB0)) + b[0xBC], at = PLACES[code];
    if (!at) return null;
    const emerald = /^(BPE|AX)/.test(code), NURSE = emerald ? 58 : 64, FIRST = emerald ? 512 : 640, PALS = emerald ? 6 : 7;
    const u8 = o => b[o], u16 = o => v.getUint16(o, true), s16 = o => v.getInt16(o, true), u32 = o => v.getUint32(o, true);
    const ptr = o => { if (o === null || o < 0 || o + 4 > b.length) return null; const p = u32(o) - 0x08000000; return p > 0 && p < b.length ? p : null; };
    const header = h => h !== null && h % 4 === 0 && h + 28 <= b.length && ptr(h) !== null && (u32(h + 4) === 0 || ptr(h + 4) !== null) && u16(h + 18) < 0x800;

    // ---- the maps
    function table() {
      const t = ptr(at.groups);
      if (t !== null && header(ptr(ptr(t)))) return [t, 0];
      const fn = at.groups - 20, to = ptr(fn + 4);                                 // the function was replaced: a jump to one that reads a table of its own, which can be scrambled
      if ((u16(fn) & 0xF8FF) !== 0x4800 || to === null) return null;
      const words = [];
      for (let p = to & ~1, n = 0; n < 32; n++, p += 2) { const op = u16(p); if ((op & 0xF800) === 0x4800) words.push(u32(((p + 4) & ~3) + 4 * (op & 255))); if ((op & 0xFF87) === 0x4700) break; }
      for (const w of words) for (const key of [0, ...words]) {
        const o = w - 0x08000000;
        if (o < 0 || o + 80 > b.length || o % 4 || key === w) continue;
        let good = 0;
        for (let g = 0; g < 20; g++) { const a = (u32(o + 4 * g) ^ key) >>> 0; if (a > 0x08000000 && a < 0x08000000 + b.length - 4 && header(ptr(a - 0x08000000))) good++; }
        if (good >= 18) return [o, key];
      }
      return null;
    }
    const found = table();
    if (!found) return null;
    const groups = [];
    for (let g = 0; g < 128; g++) {
      const o = found[0] + 4 * g;
      if (o + 4 > b.length) break;
      const a = ((u32(o) ^ found[1]) >>> 0) - 0x08000000;
      if (a <= 0 || a + 4 > b.length || a % 4) break;
      groups.push(a);
    }
    const map = (g, n) => { if (g >= groups.length || groups[g] + 4 * n + 4 > b.length) return null; const h = ptr(groups[g] + 4 * n); return header(h) ? h : null; };
    function* all() {
      const home = emerald ? 0 : 3;                                                  // the main region's towns are in this group: those first
      for (const g of [...groups.keys()].sort((x, y) => (y === home) - (x === home) || x - y)) {
        const end = Math.min(...groups.filter(a => a > groups[g]));
        for (let n = 0; n < 256 && groups[g] + 4 * n < end; n++) { const h = map(g, n); if (h === null) { if (end === Infinity) break; continue; } yield h; }
      }
    }
    // the game takes the layout by its number, not the one in the header
    const layouts = ptr(at.layouts);
    let agree = 0, seen = 0;
    const heads = [...all()], numbered = h => { const id = u16(h + 18); return id && layouts !== null ? ptr(layouts + 4 * (id - 1)) : null; };
    for (const h of heads) { seen++; if (numbered(h) === ptr(h)) agree++; }
    const layout = h => (agree > seen * .8 && numbered(h)) || ptr(h);
    const list = (h, kind, size) => { const e = ptr(h + 4), out = []; if (e === null) return out; const n = u8(e + kind), p = ptr(e + 4 + 4 * kind); if (p !== null && n <= 128 && p + n * size <= b.length) for (let i = 0; i < n; i++) out.push(p + i * size); return out; };
    const people = h => list(h, 0, 24), doors = h => list(h, 1, 8);

    // ---- pictures
    function unpack(o, most) {                                                     // the GBA's LZ77
      const size = u32(o) >>> 8, out = new Uint8Array(size);
      if (b[o] !== 0x10 || size > most) return null;
      let i = o + 4, n = 0;
      while (n < size) {
        const flags = b[i++];
        for (let k = 7; k >= 0 && n < size; k--) {
          if (!(flags >> k & 1)) { out[n++] = b[i++]; continue; }
          const x = b[i++], y = b[i++], back = ((x & 15) << 8 | y) + 1;
          for (let c = (x >> 4) + 3; c && n < size; c--, n++) out[n] = out[n - back];
        }
        if (i > b.length) return null;
      }
      return out;
    }
    const colour = c => { const f = x => { x &= 31; return x << 3 | x >> 2; }; return (255 << 24 | f(c >> 10) << 16 | f(c >> 5) << 8 | f(c)) >>> 0; };          // as a little-endian RGBA word
    const sets = new Map();
    function tileset(o) {
      if (sets.has(o)) return sets.get(o);
      const tiles = ptr(o + 4), pal = ptr(o + 8), blocks = ptr(o + 12), about = ptr(o + (emerald ? 16 : 20));
      const s = tiles === null || pal === null || blocks === null || about === null ? null : { tiles: u8(o) ? unpack(tiles, 0x8000) : b.subarray(tiles, tiles + 0x8000), pal, blocks, about };
      if (s && s.tiles && ptr(o + (emerald ? 20 : 16)) === at.moves) {              // the flowers' tiles come from their animation
        const f = ptr(at.flowers);
        if (f !== null) { s.tiles = s.tiles.slice(); s.tiles.set(b.subarray(f, f + 128), 508 * 32); }
      }
      sets.set(o, s && s.tiles ? s : null);
      return sets.get(o);
    }
    function ground(l) {
      const w = u32(l), h = u32(l + 4), cells = ptr(l + 12), one = ptr(l + 16), two = ptr(l + 20);
      if (!(w > 6 && h > 6 && w * h <= 10240) || cells === null || one === null || two === null || cells + 2 * w * h > b.length) return null;
      return { w, h, sets: [one, two], cell: (x, y) => x < 0 || y < 0 || x >= w || y >= h ? 0xC00 : u16(cells + 2 * (y * w + x)) };
    }
    function paint(g) {
      const [one, two] = g.sets.map(tileset);
      if (!one || !two) return null;
      const pals = new Uint32Array(256), W = g.w * 16, below = new Uint32Array(W * g.h * 16), above = new Uint32Array(W * g.h * 16);
      for (let p = 0; p < 13; p++) for (let i = 0; i < 16; i++) pals[p * 16 + i] = colour(u16((p < PALS ? one : two).pal + p * 32 + i * 2));
      pals[0] = 0xFF000000;                                                          // the game sets this one itself
      for (let y = 0; y < g.h; y++) for (let x = 0; x < g.w; x++) {
        const m = g.cell(x, y) & 0x3FF, s = m < FIRST ? one : two, k = m < FIRST ? m : m - FIRST;
        const kind = emerald ? u16(s.about + 2 * k) >> 12 : u32(s.about + 4 * k) >>> 29 & 3;
        for (let i = 0; i < 8; i++) {
          const t = u16(s.blocks + 16 * k + 2 * i), n = t & 0x3FF, pic = n < FIRST ? one.tiles : two.tiles, from = (n < FIRST ? n : n - FIRST) * 32;
          const out = i > 3 && kind !== 1 ? above : below, ox = x * 16 + (i & 1) * 8, oy = y * 16 + (i >> 1 & 1) * 8;          // kind 1: both layers lie under the player
          for (let q = 0; q < 64; q++) {
            const px = t & 0x400 ? 7 - (q & 7) : q & 7, py = t & 0x800 ? 7 - (q >> 3) : q >> 3, c = (pic[from + py * 4 + (px >> 1)] || 0) >> (px & 1) * 4 & 15;
            if (c) out[(oy + (q >> 3)) * W + ox + (q & 7)] = pals[(t >> 12) * 16 + c]; else if (i < 4) out[(oy + (q >> 3)) * W + ox + (q & 7)] = pals[0];
          }
        }
      }
      return { below, above };
    }

    // ---- people
    const looks = ptr(at.looks), colours = ptr(at.colours), known = new Map();
    function palette(tag) {
      for (let k = 0; colours !== null && k < 256; k++) { const o = colours + 8 * k; if (ptr(o) === null || u16(o + 6)) break; if (u16(o + 4) === tag) return ptr(o); }
      for (let o = 4; o + 4 <= b.length; o += 4) if (u32(o) === tag && ptr(o - 4) !== null && (u32(o + 8) >>> 8) === tag >>> 8) return ptr(o - 4);          // a list of the hack's own
      return null;
    }
    function person(id) {
      if (known.has(id)) return known.get(id);
      known.set(id, null);
      const o = looks === null ? null : ptr(looks + 4 * id);
      if (o === null || o + 36 > b.length) return null;
      const w = s16(o + 8), h = s16(o + 10), pics = ptr(o + 28), pal = palette(u16(o + 2));
      if (![16, 32].includes(w) || ![16, 32].includes(h) || pics === null || pal === null) return null;
      const frames = [];
      for (let f = 0; f < 9; f++) {
        const p = ptr(pics + 8 * f);
        if (p === null || u16(pics + 8 * f + 4) !== w * h / 2 || p + w * h / 2 > b.length) break;
        const out = new Uint32Array(w * h);
        for (let i = 0; i < w * h; i++) { const x = i % w, y = i / w | 0, c = b[p + ((y >> 3) * (w >> 3) + (x >> 3)) * 32 + (y & 7) * 4 + ((x & 7) >> 1)] >> (x & 1) * 4 & 15; if (c) out[i] = colour(u16(pal + 2 * c)); }
        frames.push(out);
      }
      if (frames.length) known.set(id, { w, h, frames });
      return known.get(id);
    }
    const player = person(0);
    if (!player || player.frames.length < 9) return null;

    // ---- a walk to the Pokemon Centre's door: the way with the fewest turns, from a good distance
    function way(g, h, door) {
      const [one, two] = g.sets.map(tileset);
      if (!one || !two) return null;
      const taken = new Set([...people(h), ...doors(h)].map((o, i) => i < people(h).length ? u16(o + 4) + u16(o + 6) * g.w : u16(o) + u16(o + 2) * g.w));
      const free = (x, y) => {
        const c = g.cell(x, y), m = c & 0x3FF, s = m < FIRST ? one : two, k = m < FIRST ? m : m - FIRST, does = emerald ? u16(s.about + 2 * k) & 255 : u32(s.about + 4 * k) & 0x1FF;
        return !(c & 0xC00) && (c >> 12 === 3 || c >> 12 === 0) && !(does >= 0x38 && does <= 0x3F) && does !== 2 && !taken.has(y * g.w + x);
      };
      const hidden = (x, y) => {                                                   // under a treetop or a roof
        const m = g.cell(x, y) & 0x3FF, t = m < FIRST ? one : two, k = m < FIRST ? m : m - FIRST;
        if ((emerald ? u16(t.about + 2 * k) >> 12 : u32(t.about + 4 * k) >>> 29 & 3) === 1) return false;
        for (let i = 4; i < 8; i++) if (u16(t.blocks + 16 * k + 2 * i) & 0x3FF) return true;
        return false;
      };
      const [dx, dy] = door, first = (dy + 1) * g.w + dx;
      if (!free(dx, dy + 1)) return null;
      const cost = new Map([[first * 4, 0]]), from = new Map(), queue = [[first * 4]];          // key: the place * 4 + the way he goes there from
      let best = null;
      for (let c = 0; c < queue.length && c < 400; c++) for (const key of queue[c] || []) {
        if (cost.get(key) !== c) continue;
        const p = key >> 2, x = p % g.w, y = p / g.w | 0, far = Math.abs(x - dx) + Math.abs(y - dy - 1), worth = Math.min(far, FAR) + Math.min(Math.abs(x - dx), 24) - c * .4;
        if (!best || worth > best.worth) best = { key, worth, far };
        STEPS.forEach(([sx, sy], d) => {
          if (!free(x + sx, y + sy)) return;
          const next = ((y + sy) * g.w + x + sx) * 4 + d, to = c + 1 + (d === (key & 3) ? 0 : 3) + (hidden(x + sx, y + sy) ? 6 : 0);
          if (cost.has(next) && cost.get(next) <= to) return;
          cost.set(next, to); from.set(next, key); (queue[to] = queue[to] || []).push(next);
        });
      }
      if (!best || best.far < NEAR) return null;
      const path = [];
      for (let k = best.key; k !== undefined; k = from.get(k)) path.push([(k >> 2) % g.w, (k >> 2) / g.w | 0]);
      path.push([dx, dy]);
      return path;
    }

    // only what you can get to from where a new game starts: hacks leave old maps lying around that nobody ever sees
    function open() {
      let g = null, n = null;
      for (let p = at.start; p < at.start + 24; p += 2) { const op = u16(p); if (op >> 8 === 0x20) g = g === null ? op & 255 : g; if (op >> 8 === 0x21) n = n === null ? op & 255 : n; if (op >> 11 === 0x1E) break; }
      const first = g === null || n === null ? null : map(g, n);
      if (first === null) return heads;
      const out = [first], had = new Set(out);
      for (const h of out) {
        const c = ptr(h + 12), next = doors(h).map(d => map(u8(d + 7), u8(d + 6)));
        if (c !== null && u32(c) <= 16 && ptr(c + 4) !== null) for (let i = 0; i < u32(c); i++) { const q = ptr(c + 4) + 12 * i; next.push(map(u8(q + 8), u8(q + 9))); }
        for (const m of next) if (m !== null && !had.has(m)) { had.add(m); out.push(m); }
      }
      const town = h => u8(h + 23) === 1 || u8(h + 23) === 2;
      return out.filter(town).length > 1 ? heads.filter(h => had.has(h)) : heads;
    }

    // a Pokemon Centre: the nurse is in, or it has the same rooms as one she is in (a hack can have its own nurse)
    const nurse = h => people(h).some(o => u8(o + 1) === NURSE), rooms = new Set(heads.filter(nurse).map(layout));
    const holes = (t, g) => {                                                      // blocks that are all black: a map whose tiles were replaced under it
      let n = 0;
      for (let y = 0; y < g.h; y++) for (let x = 0; x < g.w; x++) {
        let dark = true;
        for (let q = 0; q < 256 && dark; q += 5) { const k = (y * 16 + (q >> 4)) * g.w * 16 + x * 16 + (q & 15); dark = !((t.above[k] || t.below[k]) & 0xFFFFFF); }
        if (dark) n++;
      }
      return n;
    };

    const FACING = { 7: 1, 8: 0, 9: 2, 10: 3 }, maps = open(), unsure = maps === heads, centre = m => m !== null && rooms.has(layout(m)), towns = [], used = new Set();
    const isTown = h => u8(h + 23) === 1 || u8(h + 23) === 2;
    const own = unsure && heads.filter(h => isTown(h) && doors(h).some(d => { const m = map(u8(d + 7), u8(d + 6)); return centre(m) && !nurse(m); })).length > 2;          // it has nurses of its own: the old ones are leftovers
    for (const picky of [true, false]) {
    if (!picky) { if (towns.length > 2) break; towns.length = 0; used.clear(); }   // that left hardly any
    for (const h of maps) {
      if (towns.length === TOWNS) break;
      if (!isTown(h)) continue;
      const l = layout(h), g = l === null || used.has(l) ? null : ground(l);
      if (!g) continue;
      for (const d of doors(h)) {
        const inside = map(u8(d + 7), u8(d + 6));
        if (!centre(inside) || picky && own && nurse(inside)) continue;
        const walk = way(g, h, [s16(d), s16(d + 2)]), painted = walk && paint(g);
        if (!painted || picky && unsure && holes(painted, g)) continue;
        used.add(l);
        towns.push({ w: g.w * 16, h: g.h * 16, ...painted, path: walk,
          people: people(h).filter(o => !u16(o + 20) && !u8(o + 2) && !u8(o + 3) && u8(o + 1) < 240).map(o => ({ x: s16(o + 4), y: s16(o + 6), look: person(u8(o + 1)), way: FACING[u8(o + 9)] || 0 })).filter(o => o.look) });
        break;
      }
    }
    }
    return towns.length ? { player, towns } : null;
  }
  return { read: bytes => { try { return read(bytes); } catch (e) { return null; } }, _read: read };
})();
if (typeof module !== 'undefined') module.exports = Scene;
