// The source of the last upgraded game, to look through and change. A worker of its own for the page; the functions are used by the tests as well.
'use strict';
const Source = (() => {
  // ---- what somebody says: in the source "one\ntwo\lthree\pnext box$", here lines and an empty line between boxes ----
  const STRING = /^[ \t]*\.string[ \t]+"((?:[^"\\]|\\.)*)"[ \t]*(?:@.*)?$/;
  function textsOf(file, source) {
    const out = [], lines = source.split('\n');
    let label = null;
    for (let i = 0; i < lines.length; i++) {
      const l = /^(\w+)::?[ \t]*(?:@.*)?$/.exec(lines[i]);
      if (l) { label = l[1]; continue; }
      if (!STRING.test(lines[i])) { if (lines[i].trim() && !/^\s*@/.test(lines[i])) label = null; continue; }
      const from = i;
      let raw = '';
      for (let m; i < lines.length && !raw.endsWith('$') && (m = STRING.exec(lines[i])); i++) raw += m[1];
      if (label) out.push({ file, label, from, to: i, raw });
      label = null; i--;
    }
    return out;
  }
  const plain = raw => raw.replace(/\$$/, '').replace(/\\p/g, '\n\n').replace(/\\[nl]/g, '\n');
  const coded = text => text.split('\n\n').map(box => box.split('\n').map((line, i, all) => line + (i === all.length - 1 ? '' : i ? '\\l' : '\\n')).join('')).join('\\p') + '$';
  const simple = raw => coded(plain(raw)) === raw;                          // otherwise it is shown with its codes
  // back into lines of source: one for each line on the screen
  const quoted = raw => raw.split(/(?<=\\[nlp])/).map(s => `\t.string "${s}"`);

  function metrics(charmap, fonts) {
    const at = new Map(), codes = new Set();
    for (const line of charmap.split('\n')) {
      const c = /^'(\\?.)'\s*=\s*([0-9A-Fa-f]{2})\s*(?:@.*)?$/u.exec(line), n = /^(\w+)\s*=/.exec(line);
      if (c) at.set(c[1].replace(/^\\(?=.)/, ''), parseInt(c[2], 16)); else if (n) codes.add(n[1]);
    }
    const w = /gFontNormalLatinGlyphWidths\[\]\s*=\s*\{([^}]*)\}/.exec(fonts);
    return { at, codes, widths: w ? w[1].match(/\d+/g).map(Number) : [] };
  }
  const width = (line, m) => [...line.replace(/\{[^}]*\}/g, c => /^\{(PLAYER|RIVAL|STR_VAR_\d)\}$/.test(c) ? 'WWWWWWW' : '')].reduce((n, c) => n + (m.widths[m.at.get(c)] ?? 6), 0);
  const WIDE = 216;                                                          // what fits into a message box

  // What was typed, as the game wants it: {raw, told} or {wrong}
  function typed(text, before, m) {
    const codes = !simple(before);
    let t = text.replace(/\r/g, '').replace(/\u00a0/g, ' ').replace(/[ \t]+$/gm, '').replace(/^\n+|\n+$/g, ''), told = '', open = true;
    t = t.replace(/"/g, () => (open = !open) ? '”' : '“').replace(/(^|[\s(“])'/gm, '$1‘').replace(/'/g, '’').replace(/\.\.\./g, '…');
    if (!codes) t = t.replace(/\n{3,}/g, '\n\n');
    if (codes) t = t.replace(/\$+$/, '');
    const bare = (codes ? t.replace(/\\[nlp]/g, '') : t).replace(/\{([^}]*)\}/g, (all, c) => c.split(/\s+/).every(x => !x || m.codes.has(x) || /^(0x)?[0-9A-Fa-f]+$/.test(x)) ? '' : '\u0000' + all);
    const code = /\u0000(\{[^}]*\})/.exec(bare);
    if (code) return { wrong: `There’s no ${code[1]} in this game.` };
    for (const c of bare) if (c !== '\n' && c !== '\u0000' && (!m.at.has(c) || c === '$')) return { wrong: `The game’s letters don’t have “${c}”.` };
    if (codes) return { raw: t.replace(/\n/g, '') + (/\$$/.test(before) ? '$' : ''), told };
    const fits = plain(before).split('\n').every(l => width(l, m) <= WIDE);     // not a message box if its own lines are longer
    if (fits) {
      t = t.split('\n\n').map(box => {
        const out = [];
        let over = '';
        for (const line of box.split('\n')) {
          let now = over ? `${over} ${line}` : line;
          over = '';
          if (width(now, m) > WIDE) {
            const words = now.split(' ');
            now = '';
            while (words.length && (!now || width(`${now} ${words[0]}`, m) <= WIDE)) now = now ? `${now} ${words.shift()}` : words.shift();
            over = words.join(' '); told = 'Long lines went on to the next one.';
          }
          out.push(now);
        }
        while (over) { const words = over.split(' '); let now = ''; while (words.length && (!now || width(`${now} ${words[0]}`, m) <= WIDE)) now = now ? `${now} ${words.shift()}` : words.shift(); out.push(now); over = words.join(' '); }
        return out.join('\n');
      }).join('\n\n');
    }
    const [, head, tail] = /^((?:\\[nlp])*)[^]*?((?:\\[nlp])*)\$?$/.exec(before);           // breaks around it aren't shown, but they make the game wait
    return { raw: head + coded(t).slice(0, -1) + tail + '$', told };
  }
  function putText(source, label, raw) {
    const t = textsOf('', source).find(x => x.label === label), lines = source.split('\n');
    if (!t) return null;
    lines.splice(t.from, t.to - t.from, ...quoted(raw));
    return lines.join('\n');
  }

  // ---- trainers: "=== TRAINER_X ===" and what follows ----
  function trainersOf(file, source) {
    const out = [];
    for (const part of source.split(/^(?==== )/m)) {
      const m = /^=== (\w+) ===/.exec(part);
      if (!m || m[1] === 'TRAINER_NONE') continue;
      const field = n => (new RegExp(`^${n}: *(.*)$`, 'm').exec(part) || [, ''])[1].trim();
      out.push({ file, label: m[1], name: field('Name'), kind: field('Class').replace(/ Frlg$/, ''), team: [...part.split(/\n\s*\n/).slice(1)].map(p => p.split('\n')[0].replace(/ @.*/, '').replace(/^.*\((SPECIES_\w+)\).*$/, '$1').replace('SPECIES_', '').replace(/_/g, ' ').trim()).filter(Boolean), body: part });
    }
    return out;
  }
  function putTrainer(source, label, body) {
    const parts = source.split(/^(?==== )/m), i = parts.findIndex(p => p.startsWith(`=== ${label} ===`));
    if (i < 0) return null;
    parts[i] = `=== ${label} ===\n${body.replace(/\r/g, '').replace(/^\s+|\s+$/g, '')}\n\n`;
    return parts.join('');
  }

  // ---- one file out of a zip that is in memory ----
  function zip(bytes) {
    const b = new Uint8Array(bytes), v = new DataView(b.buffer, b.byteOffset, b.length), list = new Map();
    let e = b.length - 22;
    while (e >= 0 && v.getUint32(e, true) !== 0x06054b50) e--;
    let at = v.getUint32(e + 16, true);
    for (let n = v.getUint16(e + 10, true); n--;) {
      const long = v.getUint16(at + 28, true), more = v.getUint16(at + 30, true) + v.getUint16(at + 32, true);
      list.set(new TextDecoder().decode(b.subarray(at + 46, at + 46 + long)), [v.getUint16(at + 10, true), v.getUint32(at + 20, true), v.getUint32(at + 42, true), v.getUint32(at + 24, true)]);
      at += 46 + long + more;
    }
    const top = [...list.keys()][0].split('/')[0] + '/';
    return {
      names: [...list.keys()].filter(n => !n.endsWith('/')).map(n => n.slice(top.length)),
      async get(name) {
        const f = list.get(top + name);
        if (!f) return null;
        const from = f[2] + 30 + v.getUint16(f[2] + 26, true) + v.getUint16(f[2] + 28, true), d = b.subarray(from, from + f[1]);
        return f[0] ? new Uint8Array(await new Response(new Blob([d]).stream().pipeThrough(new DecompressionStream('deflate-raw'))).arrayBuffer()) : d.slice();
      },
    };
  }
  return { textsOf, plain, coded, simple, quoted, metrics, width, typed, putText, trainersOf, putTrainer, zip, WIDE };
})();
if (typeof module !== 'undefined') module.exports = Source;
else if (typeof importScripts === 'function') {
  importScripts('pieces.js');
  const TEXT = /\.(inc|s|c|h|json|party|txt|pal|mk|ld|cfg)$/, dec = new TextDecoder(), enc = new TextEncoder();
  let own = new Map(), engine = null, was = new Map(), edits = {}, sizes = null, index = null;
  const read = async p => edits[p] !== undefined ? edits[p] : original(p);
  async function original(p) { const d = own.get(p) || await engine.get(p); return d ? dec.decode(d) : null; }
  const place = f => { const m = /^data\/maps\/([^/]+)\//.exec(f); return m ? (titles.get(m[1]) || m[1].replace(/_Frlg$/, '').replace(/_/g, ' ').replace(/([a-z])([A-Z])/g, '$1 $2')) : (s => s[0].toUpperCase() + s.slice(1))(f.split('/').pop().replace(/(_frlg)?\.\w+$/, '').replace(/_/g, ' ')); };
  const titles = new Map();
  async function open(data) {
    const got = await Pieces.getSource();
    if (!got) throw new Error('no source here');
    for (const [p, d] of got.files) if (!p.startsWith('upc-reports/') && !p.startsWith('build/')) own.set(p, d);
    engine = Source.zip(data.engineZip); edits = data.edits || {};
    sizes = Source.metrics(await read('charmap.txt'), await read('src/fonts.c'));
    const names = new Map();
    for (const f of ['src/data/region_map/region_map_sections.json']) for (const s of JSON.parse(await read(f)).map_sections || []) names.set(s.id, (s.name || '').toLowerCase().replace(/(^|[^a-zé’'])([a-z])/g, (_, a, b) => a + b.toUpperCase()));
    for (const p of own.keys()) {
      const m = /^data\/maps\/(UpcMap[^/]+)\/map\.json$/.exec(p);
      if (m) { const sec = /"region_map_section": "(\w+)"/.exec(dec.decode(own.get(p))); if (sec && names.get(sec[1])) titles.set(m[1], `${names.get(sec[1])} ${m[1].replace(/UpcMap|_Frlg/g, '').replace('_', '.')}`); }
    }
    await reindex();
    return { texts: index.texts.length, trainers: index.trainers.length };
  }
  async function reindex() {
    index = { texts: [], trainers: [], scripts: [], files: [] };
    const party = own.has('.upc-emerald') ? 'src/data/trainers.party' : 'src/data/trainers_frlg.party';
    for (const p of own.keys()) {
      if (/^data\/.*\.(inc|s)$/.test(p)) { const t = await read(p); index.texts.push(...Source.textsOf(p, t)); if (/scripts\.inc$/.test(p) || /^data\/scripts\//.test(p)) index.scripts.push(p); }
    }
    index.trainers = Source.trainersOf(party, await read(party) || '');
    index.files = [...new Set([...own.keys(), ...engine.names])].filter(p => TEXT.test(p) && !/^(build|test|docs|tools|\.)/.test(p)).sort((a, b) => own.has(b) - own.has(a) || (a < b ? -1 : 1));
  }
  const words = q => q.toLowerCase().replace(/['‘]/g, '’').split(/\s+/).filter(Boolean);
  const first = t => { const s = Source.plain(t.raw).replace(/\s+/g, ' ').trim(); return s.length > 90 ? s.slice(0, 88) + '…' : s; };
  function find(kind, q) {
    const w = words(q), phrase = w.join(' '), has = s => { const l = s.toLowerCase(); return w.every(x => l.includes(x)); };
    let all;
    if (kind === 'texts') {
      all = index.texts.map(t => [Source.plain(t.raw).replace(/\s+/g, ' ').toLowerCase(), t]).filter(([s, t]) => has(s) || has(place(t.file)));
      const exact = all.filter(([s]) => s.includes(phrase));                              // the very words, when they are somewhere
      all = (exact.length ? exact : all).map(([, t]) => ({ id: [t.file, t.label], label: first(t), value: place(t.file) }));
    } else if (kind === 'trainers') all = index.trainers.filter(t => has(`${t.kind} ${t.name} ${t.label} ${t.team.join(' ')}`)).map(t => ({ id: [t.file, t.label], label: `${t.kind} ${t.name}`, value: t.team.join(', ') }));
    else if (kind === 'scripts') all = index.scripts.filter(p => has(`${place(p)} ${p}`)).sort((a, b) => place(a) < place(b) ? -1 : 1).map(p => ({ id: [p], label: place(p), value: '' }));
    else all = index.files.filter(p => has(p)).map(p => ({ id: [p], label: p, value: '' }));
    const mine = r => edits[r.id[0]] !== undefined;
    return { total: all.length, rows: all.slice(0, 40).map(r => ({ ...r, changed: mine(r) })) };
  }
  async function show(kind, [file, label]) {
    const now = await read(file), first = await original(file);
    if (kind === 'texts') {
      const pick = s => { const t = Source.textsOf(file, s).find(x => x.label === label); return t && t.raw; }, raw = pick(now), old = pick(first), codes = !Source.simple(raw);
      return { text: codes ? raw.replace(/\$$/, '') : Source.plain(raw).replace(/^\n+|\n+$/g, ''), codes, changed: raw !== old, title: place(file) };
    }
    if (kind === 'trainers') { const pick = s => (Source.trainersOf(file, s).find(x => x.label === label) || {}).body, b = pick(now); return { text: b.replace(/^=== .*\n/, '').trim(), changed: b !== pick(first), title: label.replace('TRAINER_', '').replace(/_/g, ' ') }; }
    return { text: now.replace(/\r\n/g, '\n'), changed: now !== first, title: file.split('/').slice(-2).join('/') };
  }
  async function put(kind, [file, label], text) {
    const now = await read(file);
    let next = text, told = '';
    if (kind === 'texts') {
      const t = Source.typed(text, Source.textsOf(file, now).find(x => x.label === label).raw, sizes);
      if (t.wrong) return { wrong: t.wrong };
      next = Source.putText(now, label, t.raw); told = t.told;
    } else if (kind === 'trainers') next = Source.putTrainer(now, label, text);
    else { next = now.includes('\r\n') ? text.replace(/\r?\n/g, '\r\n') : text; if (file.endsWith('.json')) try { JSON.parse(next); } catch (e) { return { wrong: `That isn’t proper JSON any more: ${e.message}` }; } }
    await keep(file, next);
    return { told, edits };
  }
  async function undo(kind, [file, label]) {
    const first = await original(file), now = await read(file);
    let next = first;
    if (kind === 'texts') next = Source.putText(now, label, Source.textsOf(file, first).find(x => x.label === label).raw);
    if (kind === 'trainers') next = Source.putTrainer(now, label, Source.trainersOf(file, first).find(x => x.label === label).body.replace(/^=== .*\n/, ''));
    await keep(file, next);
    return { edits };
  }
  async function keep(file, next) {
    if (next === await original(file)) delete edits[file]; else edits[file] = next;
    await reindex();
  }
  const does = { open, find: d => find(d.kind, d.q), show: d => show(d.kind, d.id), put: d => put(d.kind, d.id, d.text), undo: d => undo(d.kind, d.id) };
  onmessage = async ({ data }) => { try { postMessage({ n: data.n, got: await does[data.cmd](data) }); } catch (e) { postMessage({ n: data.n, error: String(e && e.message || e) }); } };
}
