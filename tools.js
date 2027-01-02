// Runs the compiled programs (GCC, the assembler, gbagfx ...) one at a time, each in a fresh instance.
// The programs see one tree of files: whatever `files.get(path)` knows, plus what they write. Works in a worker and in Node.
'use strict';

const CWD = '/game';
const modules = new Map();          // name -> {factory, wasm}

function dirname(p) { const i = p.lastIndexOf('/'); return i < 0 ? '' : p.slice(0, i); }

// A flat store of files that knows its folders.
class Files {
  constructor() { this.map = new Map(); this.dirs = new Map([['', new Set()]]); }
  addDir(d) {
    if (this.dirs.has(d)) return;
    this.dirs.set(d, new Set());
    const up = dirname(d);
    this.addDir(up);
    this.dirs.get(up).add(d.slice(up ? up.length + 1 : 0));
  }
  set(path, data) {
    this.map.set(path, data);
    const d = dirname(path);
    this.addDir(d);
    this.dirs.get(d).add(path.slice(d ? d.length + 1 : 0));
  }
  get(path) { return this.map.get(path); }
  isDir(path) { return this.dirs.has(path); }
  list(path) { return this.dirs.get(path) || []; }
  delete(path) { this.map.delete(path); const s = this.dirs.get(dirname(path)); if (s) s.delete(path.slice(path.lastIndexOf('/') + 1)); }
}

// load(name) gives {factory, wasm}: the program's JS factory and its compiled WebAssembly.Module
async function prepare(names, load) {
  await Promise.all(names.filter(n => !modules.has(n)).map(async n => modules.set(n, await load(n))));
}

function norm(p) {                   // absolute path inside the program -> path in the tree, or null
  if (!p.startsWith(CWD + '/')) return p === CWD ? '' : null;
  return p.slice(CWD.length + 1);
}

// run('as', ['-o', 'x.o', 'x.s'], {files, stdin, stdout, cwd}) -> {code, err}; stdin and stdout are paths in the tree
function run(name, argv, { files, stdin, stdout, cwd = '', outputs = [], sys = null }) {
  const it = modules.get(name);
  if (!it) throw new Error('not loaded: ' + name);
  let err = '', said = '', instance = null;
  const opts = {
    print: s => { said += s + '\n'; }, printErr: s => { err += s + '\n'; }, thisProgram: name,
    instantiateWasm(imports, done) { instance = new WebAssembly.Instance(it.wasm, imports); done(instance, it.wasm); return instance.exports; },
  };
  let mod = null;
  const back = it.factory(opts);     // resolves later, but with a synchronous start everything is ready on opts by now
  mod = opts.FS ? opts : back;
  const FS = mod.FS, MEM = FS.filesystems.MEMFS;
  FS.mkdir(CWD);
  const home = FS.lookupPath(CWD).node, dirOps = Object.assign({}, home.node_ops);
  const paths = new WeakMap([[home, '']]);
  const fileMode = 0o100644, dirMode = 0o40755;
  const wrap = node => { node.node_ops = ops; return node; };
  const ops = Object.assign({}, dirOps, {
    lookup(parent, leaf) {
      const base = paths.get(parent), p = base ? base + '/' + leaf : leaf, data = files.get(p);
      if (data !== undefined) {
        const n = MEM.createNode(parent, leaf, fileMode, 0);
        n.contents = data; n.usedBytes = data.length;
        return n;
      }
      if (files.isDir(p)) { const n = wrap(MEM.createNode(parent, leaf, dirMode, 0)); paths.set(n, p); return n; }
      throw new FS.ErrnoError(44);
    },
    mknod(parent, leaf, mode, dev) {
      const n = dirOps.mknod(parent, leaf, mode, dev);
      if (FS.isDir(mode)) { paths.set(wrap(n), (paths.get(parent) ? paths.get(parent) + '/' : '') + leaf); }
      return n;
    },
    readdir(node) { const own = Object.keys(node.contents || {}); return ['.', '..', ...new Set([...own, ...files.list(paths.get(node))])]; },
  });
  home.node_ops = ops;
  if (sys) for (const [p, data] of sys) { FS.createPath('/', dirname(p), true, true); FS.writeFile(p, data, { canOwn: true }); }
  FS.chdir(cwd ? CWD + '/' + cwd : CWD);
  const redirect = (fd, path, flags) => { const s = FS.open(CWD + '/' + path, flags); FS.streams[s.fd] = null; s.fd = fd; FS.streams[fd] = s; };
  if (stdin) redirect(0, stdin, 'r');
  if (stdout) redirect(1, stdout, 'w');
  let code;
  try { code = mod.callMain(argv); } catch (e) { code = e && e.name === 'ExitStatus' ? e.status : 1; if (code && e.name !== 'ExitStatus') err += (e && e.stack || e) + '\n'; }
  if (!code) for (const o of [...outputs, ...(stdout ? [stdout] : [])]) {
    try { files.set(o, FS.readFile(CWD + '/' + o)); } catch (e) { code = 1; err += `${name} made no ${o}\n`; }
  }
  return { code: code | 0, err, said };
}

const ALIGN = new TextEncoder().encode('.text\n\t.align\t2, 0\n');
function joined(parts) {
  const out = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
  let at = 0;
  for (const p of parts) { out.set(p, at); at += p.length; }
  return out;
}

// One job of upc/build_plan.py. `files` must hold its inputs; the outputs are in it afterwards. Returns null or what went wrong.
// what a program said about mistakes, without its warnings. One inside a macro counts where the macro is used.
function mistakes(said) {
  const lines = said.split('\n'), out = [];
  lines.forEach((l, i) => {
    const m = /^(.*?:\d+(?::\d+)?): (?:fatal )?error: (.*)$/i.exec(l);
    if (!m) { if (/^[^:]*\berror\b|undefined reference|^(cc1|as|ld)(\.\w+)?: /i.test(l) && !/warning/i.test(l)) out.push(l); return; }
    let at = m[1];
    for (let k = i + 1, n; k < lines.length && (n = /^(.*?:\d+): Info: macro invoked from here/.exec(lines[k])); k++) at = n[1];
    out.push(`${at}: error: ${m[2]}`);
  });
  const some = [...new Set(out)].slice(0, 12).join('\n');
  return some ? some + '\n' : said.slice(-1500);
}

function runJob(job, files, sys) {
  const T = '.t/', out = job.outputs[0], temps = [];
  for (const o of job.outputs) files.addDir(dirname(o));
  files.addDir('.t');
  const step = (name, argv, more = {}) => {
    const r = run(name, argv, Object.assign({ files }, more));
    if (more.stdout && more.stdout.startsWith(T)) temps.push(more.stdout);
    for (const o of more.outputs || []) if (o.startsWith(T)) temps.push(o);
    if (r.code) throw new Error(`${name} ${job.source || out}: ${mistakes(r.err)}`);
    return r;
  };
  const cpp = (input, more = []) => step('cc1', ['-E', '-quiet', ...job.cpp, '-mcpu=arm7tdmi', '-mfloat-abi=soft', '-marm', '-march=armv4t', '-isystem', '/sys/include', ...more, input, '-o', T + 'a.i'], { outputs: [T + 'a.i'], sys });
  try {
    if (job.kind === 'tool') step(job.argv[0], job.argv.slice(1), { outputs: job.outputs });
    else if (job.kind === 'cat') files.set(out, joined(job.inputs.map(i => files.get(i))));
    else if (job.kind === 'party') {
      cpp(job.source, ['-traditional-cpp']);
      step('trainerproc', ['-o', out, '-i', job.source, T + 'a.i'], { outputs: [out] });
    } else if (job.kind === 'cc') {
      cpp(job.source);
      step('preproc', ['-g', 'build/assets', T + 'a.i', 'charmap.txt'], { stdout: T + 'b.i' });
      step('cc1', ['-quiet', ...job.flags, '-fpreprocessed', T + 'b.i', '-o', T + 'c.s'], { outputs: [T + 'c.s'] });
      files.set(T + 'c.s', joined([files.get(T + 'c.s'), ALIGN]));
      step('as', [...job.as, '-o', out, T + 'c.s'], { outputs: [out] });
    } else if (job.kind === 'names') {                    // what is left of the pictures once #if has had its say
      let names = '*';
      try { cpp(job.source); names = [...new Set([...new TextDecoder().decode(files.get(T + 'a.i')).matchAll(/"((?:graphics|data|sound|build)\/[^"\n]+)"/g)].map(m => m[1]))].sort().join('\n'); } catch (e) { /* all of them, then */ }
      files.set(out, new TextEncoder().encode(names));
    } else if (job.kind === 'asm' && job.plain) step('as', [...job.as, '-o', out, job.source], { outputs: [out] });
    else if (job.kind === 'asm') {
      step('preproc', [...job.first, job.source, 'charmap.txt'], { stdout: T + 'x.c' });
      cpp(T + 'x.c');
      step('preproc', ['-ie', job.source, 'charmap.txt'], { stdin: T + 'a.i', stdout: T + 'c.s' });
      step('as', [...job.as, '-o', out, T + 'c.s'], { outputs: [out] });
    } else if (job.kind === 'link') {
      const [elf, gba, map] = job.outputs, up = '../../';
      const r = step('ld', ['-Map', up + map, '--print-memory-usage', '--gc-sections', '-T', up + 'ld_script_modern.ld', '-o', up + elf, ...job.objects, '-L', '/sys/lib', '-lc', '-lnosys', '-lgcc', '-lagbsyscall'],
        { cwd: job.folder, outputs: [elf, map], sys });
      job.usage = r.said + r.err;
      step('gbafix', [elf, ...job.fix], { outputs: [elf] });
      step('objcopy', ['-O', 'binary', elf, gba], { outputs: [gba] });
      step('gbafix', [gba, '-p', '--silent'], { outputs: [gba] });
    } else throw new Error('no such job: ' + job.kind);
    return null;
  } catch (e) { return String(e && e.message || e); } finally { for (const t of temps) files.delete(t); }
}

const api = { mistakes, Files, prepare, run, runJob, joined };
if (typeof module !== 'undefined') module.exports = api; else self.Tools = api;
