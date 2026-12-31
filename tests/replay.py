"""Record real local transfers and replay with the server gone."""
import os
import subprocess
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "bin"))
from truthy_replay import read_observation


class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/drop":
            self.close_connection = True
            return
        body, status = {
            "/empty": (b"", 200), "/none": (b"", 204), "/cut": (b"part", 200),
            "/range": (b"part", 206), "/ok": (b"part", 200), "/missing": (b"part", 404),
        }[self.path]
        self.send_response(status)
        self.send_header("Content-Length", str(len(body) + (self.path == "/cut")))
        self.end_headers()
        self.wfile.write(body)


with tempfile.TemporaryDirectory() as tmp:
    run = Path(tmp) / "run"
    subprocess.run(["sh", root / "bin/truthy-new", run, "fixture"], check=True)
    with HTTPServer(("127.0.0.1", 0), Fixture) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for name in ["empty", "none", "drop", "cut", "range", "ok", "missing"]:
                url = f"http://127.0.0.1:{server.server_port}/{name}"
                subprocess.run(["sh", root / "bin/truthy-fetch", run, url], capture_output=True,
                               timeout=5, env=dict(os.environ, NO_PROXY="127.0.0.1", no_proxy="127.0.0.1"))
        finally:
            server.shutdown()
            thread.join()
    keys = [line.split("\t")[2] for line in (run / "trace.tsv").read_text().splitlines()[2:]]
    observations = [read_observation(run, key) for key in keys]
    assert [item.state for item in observations] == [
        "empty", "no-content", "missing", "partial", "partial", "complete", "http-error"]
    assert len(set(keys)) == 7
    assert len({item.digest for item in observations}) == 2
    assert observations[3].body == b"part" and observations[3].curl_exit != 0
    assert observations[2].http_status == 0 and observations[2].curl_exit != 0
    for index, item in enumerate(observations):
        result = subprocess.run([sys.executable, root / "bin/truthy_replay.py", run,
                                 item.key, "--document"], capture_output=True)
        assert (result.returncode == 0) == (index in {0, 5})
        assert result.stdout == (b"part" if index == 5 else b"")
print("offline fetch replay passed")
