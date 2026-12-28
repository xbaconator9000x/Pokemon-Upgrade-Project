// Python in WebAssembly with the project's own code: reads the game, builds the teams, writes the copy.
'use strict';
const at = f => new URL(f, location.href).href;
let ready = null;
const start = () => ready ||= (async () => {
  const { loadPyodide } = await import(at('python/pyodide.mjs'));
  const [p, code] = await Promise.all([loadPyodide({ indexURL: at('python/') }), fetch(at('code.zip')).then(r => { if (!r.ok) throw new Error('code.zip'); return r.arrayBuffer(); })]);
  p.unpackArchive(code, 'zip', { extractDir: '/upc' });
  p.runPython('import sys\nsys.path.insert(0, "/upc")\nfrom upc import hardrom');
  return p;
})();
onmessage = async ({ data }) => {
  let p;
  try {
    p = await start();
    if (data.cmd !== 'make') return;
    p.globals.set('rom_in', new Uint8Array(data.rom));
    p.globals.set('members', data.members);
    p.globals.set('option', data.option);
    p.globals.set('say', s => postMessage({ what: 'stage', stage: s }));
    p.globals.set('tick', (a, b) => postMessage({ what: 'tick', part: a / b }));
    const got = p.runPython(`
import json
def go():
    d = bytes(rom_in.to_py())
    try:
        out, rep = hardrom.make(d, members, option, say, tick)
    except hardrom.NotRead as e:
        return None, str(e)
    rep.pop("lint")
    return out, json.dumps(rep, ensure_ascii=False)
go()
`);
    const said = got.get(1), rom = got.get(0);
    if (!rom) return postMessage({ what: 'no', why: said });
    const view = rom.getBuffer ? rom.getBuffer() : null, bytes = view ? view.data.slice() : rom.toJs();
    if (view) view.release();
    rom.destroy && rom.destroy(); got.destroy();
    p.runPython('rom_in = None');
    postMessage({ what: 'done', rom: bytes.buffer, report: said }, [bytes.buffer]);
  } catch (e) { postMessage({ what: 'wrong', text: String(e && e.message || e).slice(-1500) }); }
};
start().catch(() => { ready = null; });
