// What a build has finished, kept on the device: a build that got cut off goes on from there, and the next one only makes what is different.
// A piece is one job's result under a key made of the job, the programs and every file the job read. A wrong hit is impossible as long as that holds,
// so a job of the compiler notes down what it looked at, also what it looked for and didn't find.
'use strict';
const Pieces = (() => {
  const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');
  const sha = async d => hex(await crypto.subtle.digest('SHA-1', typeof d === 'string' ? new TextEncoder().encode(d) : d));
  let db = null, off = false;
  const open = () => db ? Promise.resolve(db) : new Promise((ok, no) => {
    const r = indexedDB.open('upgrade-pieces', 1);
    r.onupgradeneeded = () => { r.result.createObjectStore('packs'); r.result.createObjectStore('moved'); };
    r.onsuccess = () => { db = r.result; ok(db); };
    r.onerror = () => no(r.error);
  });
  const ask = async (place, mode, f) => { await open(); return new Promise((ok, no) => { const t = db.transaction(place, mode), r = f(t.objectStore(place)); t.oncomplete = () => ok(r && r.result); t.onerror = t.onabort = () => no(t.error); }); };
  const quietly = async (f, other) => { if (off) return other; try { return await f(); } catch (e) { off = true; return other; } };      // no room, or a private window: do without

  // ---- the build's pieces ----
  let salt = '', packs = new Map(), where = new Map(), looked = new Map(), used = new Set(), waiting = [], weight = 0, next = 0, writing = Promise.resolve();
  // packs: number -> [[key, [[path, bytes] ...]] ...] once read; where: key -> pack; looked: job -> the lists of files such a job has looked at
  async function start(theSalt) {
    salt = theSalt; packs = new Map(); where = new Map(); looked = new Map(); used = new Set(); waiting = []; weight = 0;
    await quietly(async () => {
      const [names, heads] = [await ask('packs', 'readonly', s => s.getAllKeys(IDBKeyRange.bound(['head'], ['head', []]))), await ask('packs', 'readonly', s => s.getAll(IDBKeyRange.bound(['head'], ['head', []])))];
      names.forEach(([, n], i) => {
        next = Math.max(next, n + 1);
        if (heads[i].salt !== salt) return;
        for (const [key, job, reads] of heads[i].list) { where.set(key, n); if (reads) learn(job, reads); }
      });
    });
    return where.size;
  }
  function learn(job, reads) { const all = looked.get(job) || looked.set(job, []).get(job); if (!all.some(r => r.length === reads.length && r.every((x, i) => x === reads[i]))) all.unshift(reads); }

  const sums = new Map();                                // path -> [version, sum]
  async function sum(files, path) {
    const v = files.version(path), had = sums.get(path);
    if (had && had[0] === v) return had[1];
    const d = files.get(path), s = d === undefined ? files.isDir(path) ? 'folder' : '-' : await sha(d);
    sums.set(path, [v, s]);
    return s;
  }
  const spec = job => JSON.stringify([job.kind, job.argv, job.source, job.cpp, job.flags, job.as, job.first, job.plain, job.outputs]);
  async function keyOf(files, spec, reads) { let all = salt + spec; for (const p of reads) all += `\n${p} ${await sum(files, p)}`; return sha(all); }

  async function find(job, files) {
    if (off || !where.size) return null;
    const s = spec(job), lists = job.headers ? looked.get(await sha(s)) || [] : [job.inputs];
    for (const reads of lists) {
      const key = await keyOf(files, s, reads), n = where.get(key);
      if (n === undefined) continue;
      if (!packs.has(n)) {
        const got = await quietly(() => ask('packs', 'readonly', st => st.get(['body', n])));
        if (!got) return null;
        packs.set(n, new Map(got));
        if (packs.size > 12) packs.delete(packs.keys().next().value);                       // read in the order they were made, so a few are enough
      }
      const made = packs.get(n) && packs.get(n).get(key);
      if (made) { used.add(n); return made; }
    }
    return null;
  }
  async function add(job, files, made, reads) {
    if (off) return;
    const s = spec(job), short = await sha(s), list = job.headers ? reads : null;
    waiting.push([await keyOf(files, s, list || job.inputs), short, list, made]);
    weight += made.reduce((n, m) => n + m[1].length, 0) + 100;
    if (weight > 1500000 || waiting.length > 400) flush();
  }
  function flush() {
    if (!waiting.length) return writing;
    const some = waiting, n = next++;
    waiting = []; weight = 0;
    used.add(n);
    return writing = writing.then(() => quietly(() => ask('packs', 'readwrite', s => {
      s.put({ salt, list: some.map(([key, job, reads]) => [key, job, reads]) }, ['head', n]);
      return s.put(some.map(([key, , , made]) => [key, made]), ['body', n]);
    })));
  }
  // after a finished game: the packs it had no use for go
  async function tidy() {
    await flush();
    await quietly(async () => { for (const [, n] of await ask('packs', 'readonly', s => s.getAllKeys(IDBKeyRange.bound(['head'], ['head', []])))) if (!used.has(n)) await ask('packs', 'readwrite', s => { s.delete(['head', n]); return s.delete(['body', n]); }); });
  }

  // ---- the converted game, before the build: [[path, bytes] ...] in parts of a few MB, packed ----
  const squeeze = async (b, how) => new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(new (how ? CompressionStream : DecompressionStream)('gzip'))).arrayBuffer());
  async function keepMoved(key, files, log, same) {
    await quietly(async () => {
      await ask('moved', 'readwrite', s => s.clear());
      let part = [], size = 0, n = 0;
      const put = async () => {
        const all = new Uint8Array(size); let at = 0;
        for (const [, b] of part) { all.set(b, at); at += b.length; }
        const names = part.map(([p, b]) => [p, b.length]), body = await squeeze(all, true), id = n++;
        part = []; size = 0;
        await ask('moved', 'readwrite', s => s.put({ names, body }, id));
      };
      for (const f of files) { part.push(f); size += f[1].length; if (size > 6000000) await put(); }
      if (part.length) await put();
      await ask('moved', 'readwrite', s => s.put({ key, parts: n, log, same }, 'done'));          // last, so a half written one doesn't count
    });
  }
  async function getMoved(key) {
    return quietly(async () => {
      const head = await ask('moved', 'readonly', s => s.get('done'));
      if (!head || head.key !== key) return null;
      const files = [];
      for (let i = 0; i < head.parts; i++) {
        const { names, body } = await ask('moved', 'readonly', s => s.get(i)), all = await squeeze(body, false);
        let at = 0;
        for (const [p, n] of names) files.push([p, all.slice(at, at += n)]);
      }
      return { files, log: head.log, same: head.same };
    }, null);
  }
  // once the game is done only the files that aren't the engine's own are kept, for "Save the source"; they go when the next game starts
  async function keepSource(folder) {
    await quietly(async () => {
      const head = await ask('moved', 'readonly', s => s.get('done'));
      if (!head || !head.same) return;
      const same = new Set(JSON.parse(head.same));
      await ask('moved', 'readwrite', s => s.delete('done'));
      for (let i = 0; i < head.parts; i++) {
        const { names, body } = await ask('moved', 'readonly', s => s.get(i)), all = await squeeze(body, false), left = [], cut = [];
        let at = 0;
        for (const [p, n] of names) { if (p.startsWith(folder) && !same.has(p.slice(folder.length))) { left.push([p.slice(folder.length), n]); cut.push(all.subarray(at, at + n)); } at += n; }
        await ask('moved', 'readwrite', s => s.delete(i));
        const packed = await squeeze(new Blob(cut), true);
        await ask('moved', 'readwrite', s => s.put({ names: left, body: packed }, ['source', i]));
      }
      await ask('moved', 'readwrite', s => s.put({ parts: head.parts, same: head.same }, 'source'));
    });
  }
  async function getSource() {
    return quietly(async () => {
      const head = await ask('moved', 'readonly', s => s.get('source'));
      if (!head) return null;
      const files = [];
      for (let i = 0; i < head.parts; i++) {
        const { names, body } = await ask('moved', 'readonly', s => s.get(['source', i])), all = await squeeze(body, false);
        let at = 0;
        for (const [p, n] of names) files.push([p, all.slice(at, at += n)]);
      }
      return { files, same: head.same };
    }, null);
  }
  const hasSource = () => quietly(async () => !!await ask('moved', 'readonly', s => s.getKey('source')), false);
  const dropMoved = () => quietly(() => ask('moved', 'readwrite', s => s.clear()));
  return { start, find, add, flush, tidy, keepMoved, getMoved, dropMoved, keepSource, getSource, hasSource, sha, get off() { return off; } };
})();
self.Pieces = Pieces;
