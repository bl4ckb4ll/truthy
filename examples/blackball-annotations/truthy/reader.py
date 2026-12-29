"""Read JSON requests on stdin. Routes are local protocol paths."""
import argparse
import json
import sys
from pathlib import Path
from .annotations import Archive, Notebook, ROUTES, encode


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("operation", choices=sorted(ROUTES) + [
        "publish", "select", "evidence", "history", "index", "read",
        "note", "inspect", "file-observation"])
    parser.add_argument("--notebook")
    args = parser.parse_args()
    archive = Archive(args.run)
    op = args.operation
    if op == "index":
        for item in archive.index():
            sys.stdout.buffer.write(encode(item))
        return
    request = json.load(sys.stdin)
    if op in ROUTES:
        if "claim_id" in request:
            request["claim"] = archive.claim(request.pop("claim_id"))
        result = archive.submit(op, **request)
    elif op in ("note", "inspect", "file-observation"):
        if not args.notebook:
            parser.error("provide --notebook outside the run")
        notebook = Notebook(archive, args.notebook)
        result = getattr(notebook, op.replace("-", "_"))(**request)
    elif op == "read":
        result = dict(metadata=archive.revision(request["revision"]),
                      text=archive.body(request["revision"]).decode())
    else:
        if op in ("publish", "evidence"):
            request["data"] = Path(request.pop("file")).read_bytes()
        result = getattr(archive, op)(**request)
    sys.stdout.buffer.write(encode(result))


if __name__ == "__main__":
    main()
