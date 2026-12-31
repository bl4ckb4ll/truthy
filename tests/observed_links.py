"""Offline extraction must follow each observation's redirect and first base tag."""
import os
import subprocess
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs

root = Path(__file__).resolve().parents[1]


class Redirect(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/a", "/b"):
            self.send_response(302)
            self.send_header("Location", self.path + "/page")
            self.end_headers()
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'<a href="result">next</a><base href="sub/"><base href="/wrong/">')


with tempfile.TemporaryDirectory() as tmp:
    run = Path(tmp) / "run"
    subprocess.run(["sh", root / "bin/truthy-new", run, "fixture"], check=True)
    with HTTPServer(("127.0.0.1", 0), Redirect) as server:
        origin = f"http://127.0.0.1:{server.server_port}"
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for name in ["a", "b"]:
                subprocess.run(["sh", root / "bin/truthy-fetch", run, origin + "/" + name],
                               env=dict(os.environ, NO_PROXY="127.0.0.1", no_proxy="127.0.0.1"),
                               timeout=10, check=True, capture_output=True)
        finally:
            server.shutdown()
            thread.join()
    keys = [row.split("\t")[2] for row in (run / "trace.tsv").read_text().splitlines()[2:]]
    assert len(set(keys)) == 2 and len(list((run / "artifacts/sha256").glob("*/body"))) == 1
    for name, key in zip(["a", "b"], keys):
        command = [sys.executable, root / "bin/truthy-links.py", "--run", run, "--observation", key]
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        assert result.stdout == f"{origin}/{name}/sub/result\n"
        assert subprocess.run(command + ["body", "https://wrong/"], capture_output=True).returncode != 0
    rows = [s.split("\t") for s in (run / "edges.tsv").read_text().splitlines() if "\tlinks-to\t" in s]
    assert len(rows) == 2 and rows[0][1] == rows[1][1]
    for row, name, key in zip(rows, ["a", "b"], keys):
        assert row[4] == f"{origin}/{name}/sub/result"
        assert parse_qs(row[5]) == {
            "mode": ["observed"], "observation": [key], "effective": [f"{origin}/{name}/page"],
            "document": ["sub/"], "resolved": [f"{origin}/{name}/sub/"]}
print("observed links passed")
