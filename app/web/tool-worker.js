// Runs jobs with the compiled programs. The host sends each job with the files this worker does not have yet.
'use strict';
importScripts('tools.js');
const files = new Tools.Files();
let sys = null;
const KEEP = /\.(h|inc|json|txt)$/;                     // read by many jobs: stay here, the rest goes after the job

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
  const { jobs, sent } = data, made = [];
  let wrong = null, usage;
  for (const [path, bytes] of sent) files.set(path, bytes);
  for (const job of jobs) {
    if ((wrong = Tools.runJob(job, files, sys))) break;
    for (const o of job.outputs) { made.push([o, files.get(o).slice()]); files.delete(o); }
    usage = job.usage || usage;
  }
  for (const [path] of sent) if (!KEEP.test(path)) files.delete(path);
  postMessage({ wrong, made: wrong ? [] : made, usage }, wrong ? [] : made.map(m => m[1].buffer));
};
