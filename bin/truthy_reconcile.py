"""Restore missing model indexes under the publication lock, without running workers."""
import fcntl
import os
import re
import sys
from pathlib import Path


def field(path):
    value = path.read_bytes()
    if not re.fullmatch(rb"[^\t\r\n]+\n", value):
        raise ValueError(f"invalid field in {path}")
    return value[:-1]


def records(directory):
    key = b"model-runs/" + directory.name.encode("ascii")
    label = b"model=" + field(directory / "model-id.txt") + b" revision=" + field(directory / "model-revision.txt")
    status = field(directory / "exit-status.txt")
    time = field(directory / "captured-utc.txt")
    hashes = re.fullmatch(rb"prompt\t([0-9a-f]{64})\nstdout\t([0-9a-f]{64})\nstderr\t[0-9a-f]{64}\n",
                          (directory / "hashes.tsv").read_bytes())
    if hashes is None or not status.isdigit():
        raise ValueError(f"invalid model capture in {directory}")
    prompt, answer = hashes.groups()
    trace = b"\t".join([time, b"model", key, label + b" prompt=" + prompt + b" stdout=" + answer + b" exit=" + status])
    edge = b"\t".join([b"prompt", prompt, b"analyzed-by", b"model-run", key, label])
    return key, trace, edge


def missing_rows(path, expected, column):
    remaining = dict(expected)
    with path.open("rb") as index:
        tail = b""
        for line in index:
            if not line.endswith(b"\n"):
                tail = line
                break
            fields = line[:-1].split(b"\t")
            model = fields[1:2] == [b"model"] if column == 2 else fields[2:4] == [b"analyzed-by", b"model-run"]
            if not model or len(fields) <= column or fields[column] not in expected:
                continue
            if remaining.pop(fields[column], None) != line[:-1]:
                raise ValueError(f"conflicting or duplicate row in {path} for {fields[column]!r}")
    additions = []
    if tail:
        candidates = [key for key, row in remaining.items() if row.startswith(tail)]
        if len(candidates) != 1:
            raise ValueError(f"ambiguous or unrelated torn row in {path}")
        additions.append(remaining.pop(candidates[0])[len(tail):])
    return additions + list(remaining.values())


def reconcile(run):
    with (run / ".capture.lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        traces, edges = {}, {}
        for capture in sorted((run / "model-runs").glob("run-*")):
            if capture.is_symlink() or not capture.is_dir():
                raise ValueError(f"invalid capture {capture}")
            key, traces_row, edges_row = records(capture)
            traces[key], edges[key] = traces_row, edges_row
        # Check both indexes for conflicts before appending to either.
        pending = [(run / name, missing_rows(run / name, expected, column))
                   for name, expected, column in (("trace.tsv", traces, 2), ("edges.tsv", edges, 4))]
        for path, rows in pending:
            if rows:
                with path.open("ab") as stream:
                    for row in rows:
                        stream.write(row + b"\n")


if __name__ == "__main__":
    os.umask(0o077)
    try:
        reconcile(Path(sys.argv[1]))
    except (OSError, ValueError) as error:
        sys.exit(f"truthy-model: {error}")
