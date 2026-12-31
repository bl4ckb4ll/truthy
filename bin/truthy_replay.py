"""Read a fetch by observation key. Never infer success from an artifact hash."""
import argparse
import hashlib
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Observation:
    key: str
    digest: str
    effective_url: str
    curl_exit: int
    http_status: int
    state: str
    body: bytes

    def document(self):
        if self.state not in {"complete", "empty"}:
            raise ValueError(f"no complete document ({self.state})")
        return self.body


def read_observation(run: Path, key: str) -> Observation:
    match = re.fullmatch(r"artifacts/sha256/([0-9a-f]{64})/fetches/observation-[A-Za-z0-9]+", key)
    if not match:
        raise ValueError("invalid observation key")
    digest = match[1]
    directory = run / key
    bucket = directory.parent.parent
    for path in (directory, directory.parent, bucket, bucket.parent, bucket.parent.parent,
                 directory / "fetch.tsv", directory / "body-state.txt", bucket / "body"):
        if path.is_symlink():
            raise ValueError("symbolic links cannot identify a frozen observation")

    data = (directory / "fetch.tsv").read_bytes().decode("utf-8")
    row = re.fullmatch(r"([^\t\r\n]+)\t([0-9]+)\t([0-9]{3})\t([^\t\r\n]*)\t[^\t\r\n]*\n", data)
    if not row:
        raise ValueError("invalid fetch metadata")
    status, http, effective = int(row[2]), int(row[3]), row[4]
    state = (directory / "body-state.txt").read_bytes()
    if state not in (b"missing\n", b"present\n"):
        raise ValueError("invalid body state")
    body = (bucket / "body").read_bytes()
    if hashlib.sha256(body).hexdigest() != digest or (state == b"missing\n" and body):
        raise ValueError("observation and stored body disagree")
    if http >= 400:
        result = "http-error"
    elif status or http == 0:
        result = "partial" if body else "missing"
    elif not 200 <= http < 300:
        result = "non-success"
    elif http in (204, 205):
        if body:
            raise ValueError("body on no-content response")
        result = "no-content"
    elif state == b"missing\n":
        result = "missing"
    elif http == 206:
        result = "partial"
    else:
        url = urlsplit(effective)
        if url.scheme not in {"http", "https"} or not url.hostname:
            raise ValueError("missing HTTP response URL")
        result = "complete" if body else "empty"
    return Observation(key, digest, effective, status, http, result, body)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("key")
    parser.add_argument("--document", action="store_true", help="write only a successful document")
    args = parser.parse_args()
    try:
        item = read_observation(args.run, args.key)
        if args.document:
            sys.stdout.buffer.write(item.document())
        else:
            print(item.state, item.curl_exit, item.http_status, len(item.body), item.effective_url, sep="\t")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
