// Runs jobs with the compiled programs. The host sends each job with the files this worker does not have yet.
'use strict';
importScripts('tools.js');
const files = new Tools.Files();
let sys = null;
const KEEP = /\.(h|inc|json|txt)$/;                     // read by many jobs: stay here, the rest goes after the job

// the same files, with a note of what gets looked at
function watched(seen) {
  return { set: (p, d) => files.set(p, d), delete: p => files.delete(p), addDir: d => files.addDir(d), list: d => files.list(d),
    get: p => { seen.add(p); return files.get(p); }, isDir: p => { seen.add(p); return files.isDir(p); } };
}

onmessage = async ({ data }) => {
  if (data.setUp) {
    sys = data.sys;
    await Tools.prepare(Object.keys(data.setUp), async name => {
      importScripts(`programs/${name}.js`);
      return { factory: self.makeTool, wasm: data.setUp[name] };
    });
    postMessage({ ready: true });
    return;
  }
  const { jobs, sent } = data, made = [], reads = [];
  let wrong = null, usage;
  for (const [path, bytes] of sent) files.set(path, bytes);
  for (const job of jobs) {
    const seen = job.headers ? new Set() : null;
    if ((wrong = Tools.runJob(job, seen ? watched(seen) : files, sys))) break;
    made.push(job.outputs.map(o => { const b = files.get(o).slice(); files.delete(o); return [o, b]; }));
    reads.push(seen && [...seen].filter(p => !p.startsWith('.t') && !job.outputs.includes(p)));
    usage = job.usage || usage;
  }
  for (const [path] of sent) if (!KEEP.test(path)) files.delete(path);
  postMessage({ wrong, made, reads, usage }, made.flat().map(m => m[1].buffer));
};
