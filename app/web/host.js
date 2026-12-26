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

let programs = null, sys = null, code = null, python = null, pool = [];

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
  const mods = await Promise.all(PROGRAMS.map(async n => [n, await WebAssembly.compile(await bytesOf(`programs/${n}.wasm`))]));
  programs = Object.fromEntries(mods);
  await Tools.prepare(PROGRAMS, async name => { const factory = await onlyOne(async () => { await script(`programs/${name}.js`); return self.makeTool; }); return { factory, wasm: programs[name] }; });
  code = await bytesOf('code.zip');
  sys = unpackSys(await gunzip(await bytesOf('sys.bin.gz')));
}

// sys.bin: a line of JSON [[path, size] ...], then the files one behind the other
function unpackSys(b) {
  const end = b.indexOf(10), list = JSON.parse(new TextDecoder().decode(b.subarray(0, end)));
  let at = end + 1;
  return list.map(([p, n]) => [p, b.slice(at, at += n)]);
}

// ---- the build ----------------------------------------------------------------------------------------------------------------
class Pool {
  constructor(n) { this.workers = Array.from({ length: n }, () => ({ w: new Worker('tool-worker.js'), has: new Map() })); }
  async start() {
    await Promise.all(this.workers.map(({ w }) => new Promise((ok, no) => { w.onmessage = () => ok(); w.onerror = e => no(new Error(e.message)); w.postMessage({ setUp: programs, sys }); })));
  }
  stop() { for (const { w } of this.workers) w.terminate(); }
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
      slot.w.onerror = e => no(new Error(e.message));
      slot.w.postMessage({ jobs, sent }, sent.map(s => s[1].buffer));
    });
  }
  async run(jobs, files, step) {
    if (jobs.some(j => j.headers)) {
      this.headers = [];
      const walk = d => { for (const n of files.list(d)) { const p = `${d}/${n}`; if (files.isDir(p)) walk(p); else if (/\.(h|inc)$/.test(p)) this.headers.push(p); } };
      walk('include');
    }
    let next = 0;
    const wrong = [];
    await Promise.all(this.workers.map(async slot => {
      while (next < jobs.length && !wrong.length) {
        const small = jobs[next].kind === 'tool' || jobs[next].kind === 'cat';          // these take a millisecond each: many at a time
        const some = jobs.slice(next, next + (small ? Math.max(1, Math.min(48, Math.ceil((jobs.length - next) / 16))) : 1));
        next += some.length;
        const r = await this.some(slot, some, files);
        if (r.wrong) { wrong.push(r.wrong); break; }
        for (const [p, b] of r.made) files.set(p, b);
        if (r.usage) some[0].usage = r.usage;
        some.forEach(step);
      }
    }));
    if (wrong.length) throw new Error(wrong[0]);
  }
}

// ---- one game ------------------------------------------------------------------------------------------------------------------
async function upgrade({ hack, base, engineZip, sources, options, workers }) {
  say('stage', { stage: 'tools' });
  await loadAll();
  python = await startPython();
  const FS = python.FS;
  let files = Engine.setUp(python, Tools, sys, code);
  FS.writeFile('/hack.gba', new Uint8Array(hack), { canOwn: true });
  FS.writeFile('/base.gba', new Uint8Array(base), { canOwn: true });
  FS.writeFile('/engine.zip', new Uint8Array(engineZip), { canOwn: true });
  FS.writeFile('/sources.json', sources);
  const which = python.runPython('import json\nfrom pathlib import Path\nfrom upc import app\napp.game_of(Path("/base.gba").read_bytes()[:0x200])');
  if (!which) throw new Error('That base game is not FireRed, LeafGreen or Emerald.');
  FS.writeFile('/list.json', await bytesOf(which === 'BPEE0' ? 'base/list-emerald.json' : 'base/list.json'));
  FS.writeFile('/index.gz', await bytesOf(`base/${which}.json.gz`));
  say('stage', { stage: 'convert' });
  python.globals.set('options_json', JSON.stringify(options));
  python.globals.set('report_step', (done, total) => say('step', { done, total }));
  const status = python.runPython('app.convert(json.loads(options_json), report_step)');
  if (status === 2 || status === 3) throw new Error(log.filter(l => l.startsWith('error:')).pop() || 'The converter could not read this game.');

  // a fresh Python for the build: the first one grew to half a gigabyte
  say('stage', { stage: 'pictures' });
  const kept = [], walk = d => { for (const n of files.list(d)) { const p = `${d}/${n}`; if (files.isDir(p)) walk(p); else if (!/^orig\/.*\.(lz|4bpp|8bpp|gbapal|bin|gba|sym)$/.test(p)) kept.push([p, files.get(p)]); } };
  walk(GAME.slice(1));
  walk('orig');
  const small = [['hack.gba', files.get('hack.gba')]];
  files = python = null;
  python = await startPython();
  files = Engine.setUp(python, Tools, sys, code);
  for (const [p, d] of [...kept, ...small]) files.set(p, d);
  kept.length = 0;

  const tree = new Engine.PythonFiles(python.FS, GAME + '/');
  const versions = new Map(), set = tree.set.bind(tree);
  tree.version = p => versions.get(p) || 0;
  tree.set = (p, b) => { versions.set(p, tree.version(p) + 1); set(p, b); };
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
  pool.stop();
  const rom = tree.get(python.runPython(`app.rom_file("${GAME}")`)).slice();
  let savemap = null;
  try { savemap = python.runPython(`app.save_map("${GAME}")`); } catch (e) { note('save converter: ' + String(e).split('\n').slice(-2)[0]); }
  if (savemap) say('savemap', { savemap });
  const summary = JSON.parse(python.runPython(`app.summary("${GAME}")`));
  postMessage({ what: 'done', rom: rom.buffer, usage, summary, log: log.join('\n') }, [rom.buffer]);
  python = null;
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
    if (data.cmd === 'save') await convertSave(data);
  } catch (e) {
    for (const { w } of pool.workers || []) w.terminate();
    const text = String(e && e.message || e);
    postMessage({ what: 'wrong', text, log: log.join('\n') + '\n' + (e && e.stack || '') });
  }
};
