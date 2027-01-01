// The converter: Python in WebAssembly with the project's own code in it. Lives in one worker (or in Node for tests) and keeps the game's files.
'use strict';

// The files of Python's file system as the programs in tools.js want them, below `root`.
class PythonFiles {
  constructor(FS, root) { this.FS = FS; this.root = root; }
  node(path) { try { return this.FS.lookupPath(this.root + path, { follow: true }).node; } catch (e) { return null; } }
  get(path) {
    const n = this.node(path);
    if (!n || !this.FS.isFile(n.mode)) return undefined;
    return n.contents ? n.contents.subarray(0, n.usedBytes) : new Uint8Array(0);
  }
  isDir(path) { const n = this.node(path); return !!n && this.FS.isDir(n.mode); }
  list(path) { const n = this.node(path); return n ? Object.keys(n.contents) : []; }
  addDir(path) { this.FS.mkdirTree(this.root + path); }
  set(path, data) { const i = path.lastIndexOf('/'); if (i > 0) this.addDir(path.slice(0, i)); this.FS.writeFile(this.root + path, data, { canOwn: true }); }
  delete(path) { try { this.FS.unlink(this.root + path); } catch (e) { /* was not there */ } }
}

// tools: the module tools.js exports; python: a started Pyodide; sys: [[path, bytes]] of the C library
function setUp(python, tools, sys, code) {
  const FS = python.FS, all = new PythonFiles(FS, '/');
  python.unpackArchive(code, 'zip', { extractDir: '/upc' });
  const inside = a => a.startsWith('/') && !a.startsWith('/sys/') ? '/game' + a : a;
  python.registerJsModule('page', {
    tool(name, argv, stdin) {
      const r = tools.run(name, argv.toJs().map(inside), { files: all, sys: name === 'cc1' ? sys : null, outputs: name === 'cc1' ? ['tmp/upc-cc1.out'] : [] });
      return [r.code, r.said, r.err];
    },
    // the same with more to say: where it runs, and which files it reads and writes (paths without the first slash, "" for none)
    toolIn(name, argv, cwd, stdin, stdout, output) {
      const r = tools.run(name, argv.toJs().map(inside), { files: all, sys: name === 'cc1' || name === 'ld' ? sys : null, cwd, stdin, stdout, outputs: output ? [output] : [] });
      return [r.code, r.said, r.err];
    },
  });
  python.runPython(`
import sys
sys.path.insert(0, "/upc")
import page
from upc import app
app.install(lambda name, argv, stdin: tuple(page.tool(name, argv, stdin)), lambda *a: tuple(page.toolIn(*a)))
`);
  return all;
}

const engine = { PythonFiles, setUp };
if (typeof module !== 'undefined') module.exports = engine; else self.Engine = engine;
