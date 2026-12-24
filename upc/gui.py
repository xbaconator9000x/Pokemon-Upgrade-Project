"""`upc gui`: a small local web page to pick a ROM, tick the upgrade options and press Upgrade.

Standard library only. It listens on 127.0.0.1, takes the ROM as an upload, runs `upc upgrade` as a child process and shows
its log; the finished ROM is offered as a download. Nothing leaves the computer."""
from __future__ import annotations

import html
import json
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import settings

EXTRAS = Path(__file__).with_name("data") / "engine_extras.txt"
JOB: dict = {"state": "idle", "log": [], "rom": None, "name": ""}
LOCK = threading.Lock()

PAGE = """<!doctype html><meta charset=utf-8><title>Pokemon Upgrade Project</title>
<style>body{font:16px system-ui;max-width:720px;margin:2em auto;padding:0 1em}label{display:block;margin:.3em 0}
pre{background:#111;color:#ddd;padding:1em;height:16em;overflow:auto}button{font-size:1em;padding:.5em 1.2em}</style>
<h1>Pokemon Upgrade Project</h1>
<form id=f><p><input type=file name=rom accept=.gba required></p>
<label><input type=checkbox name=keep_intro %(keep_intro)s> Keep the expansion's opening splash</label>
<label>Menus and wording: <select name=look><option value=auto %(look_auto)s>the game's own (recommended)</option>
<option value=words %(look_words)s>the game's words, the new engine's screens</option><option value=expansion %(look_expansion)s>the new engine's</option></select></label>
<label>Shiny chance, out of 65536 (16 = 1 in 4096, 8 = 1 in 8192): <input type=number name=shiny_odds value=%(shiny_odds)s min=1 max=4096></label>
<label>Extra switches to keep modern (one per line):<br><textarea name=keep rows=4 cols=50>%(keep)s</textarea></label>
<p><button>Upgrade</button></p></form><pre id=log>Ready.</pre><p id=dl></p>
<div id=sv style="display:none"><h2>Convert a save</h2><p>Pick the old .sav (from the game this was made from). The converted save is for the upgraded ROM.</p>
<input type=file id=sav accept=.sav><button id=cv>Convert</button> <span id=cvm></span></div>
<script>
const f=document.getElementById('f'),log=document.getElementById('log');
f.onsubmit=async e=>{e.preventDefault();const d=new FormData(f);
 const q=new URLSearchParams({keep_intro:d.get('keep_intro')?1:0,look:d.get('look'),shiny_odds:d.get('shiny_odds'),keep:d.get('keep').split('\\n').map(s=>s.trim()).filter(Boolean).join(',')});
 const r=await fetch('/start?'+q,{method:'POST',headers:{'X-Name':d.get('rom').name},body:d.get('rom')});log.textContent=await r.text();poll()};
async function poll(){const j=await (await fetch('/status')).json();log.textContent=j.log.join('\\n');log.scrollTop=log.scrollHeight;
 if(j.state=='done')document.getElementById('sv').style.display='block';
 if(j.state=='running')setTimeout(poll,2000);else if(j.state=='done')document.getElementById('dl').innerHTML='<a href=/rom>Download '+j.name+'</a>'}
document.getElementById('cv').onclick=async()=>{const fl=document.getElementById('sav').files[0];if(!fl)return;
 const r=await fetch('/convertsave',{method:'POST',body:fl});const m=document.getElementById('cvm');
 if(!r.ok){m.textContent=await r.text();return}
 const a=document.createElement('a');a.href=URL.createObjectURL(await r.blob());a.download=fl.name.replace(/\\.sav$/,'')+' converted.sav';a.click();m.textContent='Done.'};
poll();
</script>"""


def _run(rom: Path, s: dict, name: str) -> None:
    sf = Path(tempfile.mkdtemp(prefix="upc-gui-")) / "settings.json"
    settings.save(s, sf)
    cmd = [sys.executable, "-m", "upc", "upgrade", str(rom), "--settings", str(sf)]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in proc.stdout:
        with LOCK:
            JOB["log"].append(line.rstrip())
            JOB["log"] = JOB["log"][-400:]
    rc = proc.wait()
    out = rom.with_name(rom.stem + " upgraded.gba")
    with LOCK:
        if rc == 0 and out.is_file():
            JOB.update(state="done", rom=str(out), name=out.name,
                       savemap=str(rom.with_name(rom.stem + "-upgrade-tree") / "save-converter" / "map.json"))
        else:
            JOB["state"] = "failed"
            JOB["log"].append(f"failed (exit {rc})")


class H(BaseHTTPRequestHandler):
    def _send(self, body: bytes, ctype="text/html; charset=utf-8", code=200, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            s = settings.load()
            self._send((PAGE % {"keep_intro": "checked" if s["keep_intro"] else "", "shiny_odds": s["shiny_odds"],
                                **{f"look_{k}": "selected" if s["look"].replace("own", "auto") == k else "" for k in ("auto", "words", "expansion")},
                                "keep": html.escape("\n".join(s["keep"]))}).encode())
        elif self.path == "/status":
            with LOCK:
                self._send(json.dumps(JOB).encode(), "application/json")
        elif self.path == "/rom" and JOB.get("rom"):
            self._send(Path(JOB["rom"]).read_bytes(), "application/octet-stream",
                       extra={"Content-Disposition": f'attachment; filename="{JOB["name"]}"'})
        else:
            self._send(b"not found", "text/plain", 404)

    def _convert_save(self):
        from . import savecv
        mp = JOB.get("savemap")
        if not mp or not Path(mp).is_file():
            return self._send(b"No save converter for this upgrade (it needs the vanilla pokefirered source).", "text/plain", 409)
        data = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        try:
            out, _ = savecv.convert(data[:0x20000], json.loads(Path(mp).read_text()))
        except Exception as e:
            return self._send(f"Could not convert: {e}".encode(), "text/plain", 400)
        self._send(out, "application/octet-stream")

    def do_POST(self):
        if self.path.startswith("/convertsave"):
            return self._convert_save()
        if not self.path.startswith("/start"):
            return self._send(b"not found", "text/plain", 404)
        with LOCK:
            if JOB["state"] == "running":
                return self._send(b"An upgrade is already running.", "text/plain", 409)
        from urllib.parse import parse_qs, urlparse
        q = parse_qs(urlparse(self.path).query)
        n = int(self.headers.get("Content-Length", 0))
        data = self.rfile.read(n)
        work = Path(tempfile.mkdtemp(prefix="upc-rom-"))
        rom = work / (Path(self.headers.get("X-Name", "game.gba")).name or "game.gba")
        rom.write_bytes(data)
        s = settings.load()
        s["keep_intro"] = q.get("keep_intro", ["0"])[0] == "1"
        s["look"] = q.get("look", ["auto"])[0] if q.get("look", ["auto"])[0] in ("auto", "own", "words", "expansion") else "auto"
        s["shiny_odds"] = int(q.get("shiny_odds", ["16"])[0])
        s["keep"] = [k for k in q.get("keep", [""])[0].split(",") if k]
        with LOCK:
            JOB.update(state="running", log=["Starting. A full upgrade takes about ten minutes."], rom=None, name="")
        threading.Thread(target=_run, args=(rom, s, rom.name), daemon=True).start()
        self._send(b"Started.", "text/plain")

    def log_message(self, *a):
        pass


def serve(port: int = 8765) -> int:
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    print(f"Open http://127.0.0.1:{port} in your browser. Ctrl+C to stop.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0
