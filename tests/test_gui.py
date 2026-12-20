import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from upc import gui


def test_page_and_status():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), gui.H)
    t = threading.Thread(target=srv.serve_forever, daemon=True); t.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    page = urllib.request.urlopen(base + "/").read().decode()
    assert "Upgrade" in page and "shiny_odds" in page
    st = json.loads(urllib.request.urlopen(base + "/status").read())
    assert st["state"] in ("idle", "running", "done", "failed")
    srv.shutdown()
