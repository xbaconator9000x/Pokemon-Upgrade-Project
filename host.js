// The worker that owns the game: converts it with Python, then hands the build out to the tool workers and collects what they make.
'use strict';
// Python wants a module worker, and those have no importScripts
async function script(url) { const r = await fetch(url); if (!r.ok) throw new Error(`${url}: ${r.status}`); (0, eval)(`${await r.text()}\n//# sourceURL=${url}`); }
const PROGRAMS = ['cc1', 'as', 'ld', 'objcopy', 'objdump', 'nm', 'gbafix', 'gbagfx', 'preproc', 'scaninc', 'compresSmol', 'compresSmolTilemap', 'jsonproc', 'mapjson', 'mid2agb', 'wav2agb', 'trainerproc'];
const GAME = '/work/game';
const wait = ms => new Promise(r => setTimeout(r, ms));
const bytesOf = async url => { const r = await fetch(url); if (!r.ok) throw new Error(`${url}: ${r.status}`); return new Uint8Array(await r.arrayBuffer()); };
const say = (what, more) => postMessage(Object.assign({ what }, more));
const log = [];
const note = line => { log.push(line); say('line', { line }); };

let salt = '', programs = null, sys = null, code = null, python = null, pool = [];

async function gunzip(bytes) { return new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()); }

async function startPython() {
  const { loadPyodide } = await import(new URL('python/pyodide.mjs', location.href).href);
  const p = await loadPyodide({ indexURL: new URL('python/', location.href).href });
  p.setStdout({ batched: note });
  p.setStderr({ batched: note });
  return p;
}

let queue = Promise.resolve();
const onlyOne = f => (queue = queue.then(f));                                     // they all leave their maker under the same name

async function loadAll() {
  if (programs) return;
  await script('tools.js');
  await script('engine.js');
  await script('pieces.js');
  const sums = {}, mods = await Promise.all(PROGRAMS.map(async n => { const b = await bytesOf(`programs/${n}.wasm`); sums[n] = await Pieces.sha(b); return [n, await WebAssembly.compile(b)]; }));
  programs = Object.fromEntries(mods);
  await Tools.prepare(PROGRAMS, async name => { const factory = await onlyOne(async () => { await script(`programs/${name}.js`); return self.makeTool; }); return { factory, wasm: programs[name] }; });
  code = await bytesOf('code.zip');
  const packed = await bytesOf('sys.bin.gz');
  salt = await Pieces.sha(JSON.stringify([PROGRAMS.map(n => sums[n]), await Pieces.sha(packed), await Pieces.sha(await bytesOf('tools.js'))]));
  sys = unpackSys(await gunzip(packed));
}

// sys.bin: a line of JSON [[path, size] ...], then the files one behind the other
function unpackSys(b) {
  const end = b.indexOf(10), list = JSON.parse(new TextDecoder().decode(b.subarray(0, end)));
  let at = end + 1;
  return list.map(([p, n]) => [p, b.slice(at, at += n)]);
}

// ---- the build ----------------------------------------------------------------------------------------------------------------
class Pool {
  constructor(n) { this.workers = Array.from({ length: n }, () => ({ w: null, has: new Map() })); this.lost = 0; }
  async start() { await Promise.all(this.workers.map(slot => this.hire(slot))); }
  hire(slot) {
    if (slot.w) slot.w.terminate();
    slot.w = new Worker('tool-worker.js'); slot.has = new Map();
    return new Promise((ok, no) => { slot.w.onmessage = () => ok(); slot.w.onerror = e => no(new Error(e.message)); slot.w.postMessage({ setUp: programs, sys }); });
  }
  stop() { for (const { w } of this.workers) if (w) w.terminate(); this.workers = []; }
  some(slot, jobs, files) {
    const sent = [], keep = /\.(h|inc|json|txt)$/, once = new Set();
    for (const job of jobs) for (const i of job.headers ? [...job.inputs, ...this.headers] : job.inputs) {
      if (once.has(i)) continue;
      once.add(i);
      const d = files.get(i);
      if (d === undefined || (keep.test(i) && slot.has.get(i) === d.length + ':' + files.version(i))) continue;
      sent.push([i, d.slice()]);
      if (keep.test(i)) slot.has.set(i, d.length + ':' + files.version(i));
    }
    return new Promise((ok, no) => {
      slot.w.onmessage = ({ data }) => ok(data);
      slot.w.onerror = e => no(new Error(e.message || 'a helper stopped'));
      slot.w.postMessage({ jobs, sent }, sent.map(s => s[1].buffer));
    });
  }
  async run(jobs, files, step) {
    if (jobs.some(j => j.headers)) {
      this.headers = [];
      const walk = d => { for (const n of files.list(d)) { const p = `${d}/${n}`; if (files.isDir(p)) walk(p); else if (/\.(h|inc)$/.test(p)) this.headers.push(p); } };
      walk('include');
    }
    const todo = [], tries = new Map(), at = jobs.length && PIECES.has(jobs[0].kind);
    for (const job of jobs) {                                                     // finished in an earlier go
      const made = at && await Pieces.find(job, files);
      if (made) { for (const [p, b] of made) files.set(p, b.slice()); this.found = (this.found || 0) + 1; step(job); } else todo.push(job);
    }
    this.made = (this.made || 0) + todo.length;
    let wrong = null;
    const work = async slot => {
      while (todo.length && !wrong) {
        const small = todo[0].kind === 'tool' || todo[0].kind === 'cat', alone = tries.has(todo[0]);          // these take a millisecond each: many at a time
        const some = todo.splice(0, small && !alone ? Math.max(1, Math.min(48, Math.ceil(todo.length / 16))) : 1);
        let r;
        try { r = await this.some(slot, some, files); } catch (e) { r = { wrong: String(e && e.message || e), made: [], reads: [] }; }
        for (let i = 0; i < r.made.length; i++) {
          for (const [p, b] of r.made[i]) files.set(p, b);
          if (r.usage) some[i].usage = r.usage;
          if (at) await Pieces.add(some[i], files, r.made[i].map(([p, b]) => [p, b.slice()]), r.reads[i]);
          step(some[i]);
        }
        if (!r.wrong) continue;
        const left = some.slice(r.made.length), bad = left[0];                        // most likely short of memory: a new helper, or one helper fewer
        if (careful && !/memory|allocat|stopped|range/i.test(r.wrong)) { wrong = r.wrong; break; }
        tries.set(bad, (tries.get(bad) || 0) + 1);
        note(`again (${tries.get(bad)}): ${r.wrong.slice(0, 300)}`);
        if (tries.get(bad) > 3) { wrong = r.wrong; break; }
        for (const j of left) if (!tries.has(j)) tries.set(j, 0);
        todo.unshift(...left);
        this.lost++;
        if (this.workers.length > 1 && /memory|allocat|stopped|range/i.test(r.wrong)) { slot.w.terminate(); this.workers.splice(this.workers.indexOf(slot), 1); return; }
        await wait(500);
        try { await this.hire(slot); } catch (e) { wrong = r.wrong; break; }
      }
    };
    while (todo.length && !wrong) await Promise.all(this.workers.map(work));           // round again: a job can come back after the others went home
    if (wrong) throw new Error(wrong);
  }
}
const PIECES = new Set(['tool', 'cat', 'cc', 'asm', 'party', 'names']);

// ---- one game ------------------------------------------------------------------------------------------------------------------
async function upgrade({ hack, base, engineZip, sources, modern, options, workers }) {
  say('stage', { stage: 'tools' });
  await loadAll();
  const about = await Pieces.sha(JSON.stringify([salt, options, await Pieces.sha(sources), ...await Promise.all([hack, base, engineZip, code, ...await Promise.all(['pieces.js', 'engine.js'].map(bytesOf))].map(Pieces.sha))]));
  let kept = null;
  const before = await Pieces.getMoved(about);
  if (before) { kept = before.files; log.push(...before.log); note('picking up where it stopped'); say('stage', { stage: 'pictures' }); }
  else {
  python = await startPython();
  const FS = python.FS;
  let files = Engine.setUp(python, Tools, sys, code);
  FS.writeFile('/hack.gba', new Uint8Array(hack), { canOwn: true });
  FS.writeFile('/base.gba', new Uint8Array(base), { canOwn: true });
  FS.writeFile('/engine.zip', new Uint8Array(engineZip), { canOwn: true });
  FS.writeFile('/sources.json', sources);
  if (modern) FS.writeFile('/modern.gz', new Uint8Array(modern));
  const which = python.runPython('import json\nfrom pathlib import Path\nfrom upc import app\napp.game_of(Path("/base.gba").read_bytes()[:0x200])');
  if (!which) throw new Error('That base game is not FireRed, LeafGreen, Ruby, Sapphire or Emerald.');
  FS.writeFile('/list.json', await bytesOf(which === 'BPEE0' ? 'base/list-emerald.json' : which.startsWith('AX') ? 'base/list-ruby.json' : 'base/list.json'));
  FS.writeFile('/index.gz', await bytesOf(`base/${which}.json.gz`));
  say('stage', { stage: 'convert' });
  python.globals.set('options_json', JSON.stringify(options));
  python.globals.set('report_step', (done, total) => say('step', { done, total }));
  const status = python.runPython('app.convert(json.loads(options_json), report_step)');
  if (status === 2 || status === 3) throw new Error(log.filter(l => l.startsWith('error:')).pop() || 'The converter could not read this game.');

  const same = python.runPython(`app.same_as_engine("${GAME}")`);                  // before the build: what needn't be kept for "Save the source"

  // a fresh Python for the build: the first one grew to half a gigabyte
  say('stage', { stage: 'pictures' });
  kept = [];
  const walk = d => { for (const n of files.list(d)) { const p = `${d}/${n}`; if (files.isDir(p)) walk(p); else if (!/^orig\/.*\.(lz|4bpp|8bpp|gbapal|bin|gba|sym)$/.test(p) || /^orig\/poke(leafgreen|firered_rev)\w*\.gba$/.test(p)) kept.push([p, files.get(p)]); } };
  walk(GAME.slice(1));
  walk('orig');
  // (LeafGreen and FireRed 1.1: the save converter lays the original out anew, so that one stays)
  kept.push(['hack.gba', files.get('hack.gba')]);
  files = python = null;
  await Pieces.keepMoved(about, kept, log, same);
  }
  python = await startPython();
  const files = Engine.setUp(python, Tools, sys, code);
  for (const [p, d] of kept) files.set(p, d);
  kept.length = 0;

  const { rom, usage } = await build(files, workers);
  let savemap = null;
  try { savemap = python.runPython(`app.save_map("${GAME}")`); } catch (e) { note('save converter: ' + String(e).split('\n').slice(-2)[0]); }
  if (savemap) say('savemap', { savemap });
  const summary = JSON.parse(python.runPython(`app.summary("${GAME}")`));
  await Pieces.tidy();
  python = null;
  await Pieces.keepSource(GAME.slice(1) + '/');
  postMessage({ what: 'done', rom: rom.buffer, usage, summary, source: await Pieces.hasSource(), log: log.join('\n') }, [rom.buffer]);
}

// the tree that lies in GAME becomes a ROM; what was made before and still fits is taken from Pieces
async function build(files, workers) {
  const tree = new Engine.PythonFiles(python.FS, GAME + '/');
  const versions = new Map(), set = tree.set.bind(tree);
  tree.version = p => { const n = tree.node(p); return `${versions.get(p) || 0} ${n ? +(n.mtime || n.timestamp || 0) : ''}`; };      // Python writes some files itself
  const drop = tree.delete.bind(tree);
  tree.delete = p => { versions.set(p, (versions.get(p) || 0) + 1); drop(p); };
  tree.set = (p, b) => { versions.set(p, (versions.get(p) || 0) + 1); set(p, b); };
  await Pieces.start(salt);
  pool = new Pool(workers);
  await pool.start();
  const next = python.runPython(`
import json, os
from upc import app
app.rounds("${GAME}")
`);
  let usage = '';
  for (;;) {
    const got = next();
    if (!got) break;
    const [title, text, share, of] = got.toJs(), jobs = JSON.parse(text);
    say('stage', { stage: { 'compiling': 'compile', 'putting the ROM together': 'link' }[title] || 'pictures', title });
    let done = 0, shown = 0;
    const step = job => { done++; if (job && job.usage) usage = job.usage; if (Date.now() - shown > 200) { shown = Date.now(); say('step', { done: share + (of - share) * done / jobs.length, total: 1 }); } };
    for (const job of jobs.filter(j => j.reads)) {                     // needs the whole tree at hand, which only this worker has
      const wrong = Tools.runJob(job, tree, sys);
      if (wrong) throw new Error(wrong);
      step(job);
    }
    await pool.run(jobs.filter(j => !j.reads), tree, step);
    say('step', { done: of, total: 1 });
  }
  note(`${pool.found || 0} pieces were here already, ${pool.made} made` + (pool.lost ? `, ${pool.lost} helpers lost` : ''));
  pool.stop();
  const rom = tree.get(python.runPython(`app.rom_file("${GAME}")`)).slice();
  return { rom, usage };
}

// the last game again, with what was changed in its source; or a source from elsewhere
async function rebuild({ engineZip, edits, zip, workers }) {
  say('stage', { stage: 'tools' });
  await loadAll();
  const got = zip ? null : await Pieces.getSource();
  if (!zip && !got) throw new Error('no source here');
  python = await startPython();
  const files = Engine.setUp(python, Tools, sys, code);
  say('stage', { stage: 'pictures' });
  python.runPython('from upc import app');
  if (zip) {
    python.FS.writeFile('/source.zip', new Uint8Array(zip), { canOwn: true });
    python.runPython(`app.unpack_source("${GAME}")`);
    python.FS.unlink('/source.zip');
  } else {
    python.FS.writeFile('/engine.zip', new Uint8Array(engineZip), { canOwn: true });
    while (got.files.length) { const [p, d] = got.files.pop(); files.set(GAME.slice(1) + '/' + p, d); }
    python.globals.set('source_same', got.same);
    python.runPython(`app.lay_out_source("${GAME}", source_same)`);
    python.FS.unlink('/engine.zip');
    putEdits(files, edits);
  }
  careful = true;
  const { rom } = await build(files, workers);
  const size = python.runPython(`from upc import port\nport.real_size(app.Path("${GAME}") / app.rom_file("${GAME}"))`);
  if (zip) await Pieces.flush(); else await Pieces.tidy();
  python = null;
  postMessage({ what: 'done', rom: rom.buffer, size, log: log.join('\n') }, [rom.buffer]);
}
const putEdits = (files, edits) => { for (const [p, t] of Object.entries(edits || {})) files.set(GAME.slice(1) + '/' + p, new TextEncoder().encode(t)); };
let careful = false;                                                               // somebody typed in this source: a mistake in it stays one, however often it is tried

// the play rules for a game that has the engine already
async function rules({ hack, print, files }) {
  await loadAll();
  python = await startPython();
  Engine.setUp(python, Tools, sys, code);
  python.FS.writeFile('/hack.gba', new Uint8Array(hack), { canOwn: true });
  python.FS.writeFile('/print.gz', new Uint8Array(print), { canOwn: true });
  python.FS.writeFile('/engine.json', files);
  const told = JSON.parse(python.runPython('from upc import app\napp.rules()'));
  if (told.error) throw new Error(told.error);
  const rom = python.FS.readFile('/out.gba');
  python = null;
  postMessage({ what: 'done', rom: rom.buffer, rules: told, log: log.join('\n') }, [rom.buffer]);
}

// the source of the game that was finished last, named and noted
async function saveSource({ name, engineZip, github, edits }) {
  await loadAll();
  const got = await Pieces.getSource();
  if (!got) throw new Error('no source here');
  python = await startPython();
  const files = Engine.setUp(python, Tools, sys, code);
  python.FS.writeFile('/engine.zip', new Uint8Array(engineZip), { canOwn: true });
  while (got.files.length) { const [p, d] = got.files.pop(); files.set(GAME.slice(1) + '/' + p, d); }
  putEdits(files, edits);
  python.globals.set('source_name', name);
  python.globals.set('source_same', got.same);
  python.runPython(`app.save_source("${GAME}", source_same, source_name, "/source.zip", github=${github ? 'True' : 'False'})`);
  const zip = files.get('source.zip').slice();
  python = null;
  postMessage({ what: 'source', zip: zip.buffer }, [zip.buffer]);
}

async function convertSave({ save, map }) {
  await loadAll();
  python = python || await startPython();
  if (!python.convertsSaves) { Engine.setUp(python, Tools, sys, code); python.convertsSaves = true; }
  python.FS.writeFile('/old.sav', new Uint8Array(save));
  python.FS.writeFile('/map.json', map);
  const said = python.runPython('from upc import app\napp.convert_save("/old.sav", "/map.json", "/new.sav")');
  const out = python.FS.readFile('/new.sav');
  postMessage({ what: 'save', save: out.buffer, said }, [out.buffer]);
}

onmessage = async ({ data }) => {
  try {
    if (data.cmd === 'upgrade') await upgrade(data);
    if (data.cmd === 'rebuild') await rebuild(data);
    if (data.cmd === 'source') await saveSource(data);
    if (data.cmd === 'rules') await rules(data);
    if (data.cmd === 'save') await convertSave(data);
  } catch (e) {
    for (const { w } of pool.workers || []) if (w) w.terminate();
    if (self.Pieces) await Pieces.flush();
    const text = String(e && e.message || e);
    postMessage({ what: 'wrong', text, log: log.join('\n') + '\n' + (e && e.stack || '') });
  }
};
