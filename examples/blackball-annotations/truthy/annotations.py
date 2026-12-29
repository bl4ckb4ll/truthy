"""Local annotation protocol v1. All spans are half-open UTF-8 byte ranges."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

ROUTES = {f"/{action}/{role}" for action in ("agree", "dispute", "flag", "comment")
          for role in ("human", "agent")}


def require(condition):
    if not condition:
        raise ValueError("invalid annotation record or reference")


def nonempty(*values):
    require(all(type(value) is str and value.strip() for value in values))


def encode(record):
    return (json.dumps(record, sort_keys=True, ensure_ascii=False,
                       allow_nan=False, separators=(",", ":")) + "\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def put(directory, data):
    directory.mkdir(parents=True, exist_ok=True)
    key = digest(data)
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as stream:
        stream.write(data)
    try:
        try:
            os.link(stream.name, directory / key)
        except FileExistsError:
            require(get(directory, key) == data)
    finally:
        Path(stream.name).unlink()
    return key


def get(directory, key):
    require(type(key) is str and re.fullmatch("[0-9a-f]{64}", key))
    path = directory / key
    require(not path.is_symlink())
    data = path.read_bytes()
    require(digest(data) == key)
    return data


def record(directory, key):
    data = get(directory, key)
    item = json.loads(data)
    require(type(item) is dict and encode(item) == data)
    return item


class Archive:
    def __init__(self, run):
        self.run = Path(run).resolve()
        require((self.run / "claims.tsv").is_file())
        self.root = self.run / "annotations-v1"
        self.objects = self.root / "sha256"
        self.revisions = self.root / "revisions"

    def revision(self, key):
        first = None
        while key is not None:
            row = record(self.revisions, key)
            require(set(row) == {"publication", "source", "author", "change", "body", "previous"})
            nonempty(row["publication"], row["source"], row["author"], row["change"])
            get(self.objects, row["body"]).decode()
            first = first or row
            require(row["publication"] == first["publication"])
            key = row["previous"]
        require(first is not None)
        return first

    def publish(self, publication, source, author, change, data, previous=None):
        nonempty(publication, source, author, change)
        data.decode()
        if previous is not None:
            require(self.revision(previous)["publication"] == publication)
        return put(self.revisions, encode(dict(publication=publication, source=source,
                   author=author, change=change, previous=previous, body=put(self.objects, data))))

    def body(self, revision):
        return get(self.objects, self.revision(revision)["body"])

    def select(self, revision, start, quote):
        nonempty(quote)
        require(type(start) is int and start >= 0)
        end = start + len(quote.encode())
        require(self.body(revision)[start:end] == quote.encode())
        return dict(revision=revision, start=start, end=end, quote=quote)

    def check_target(self, target):
        require(type(target) is dict and type(target.get("end")) is int)
        require(target == self.select(target["revision"], target["start"], target["quote"]))

    def evidence(self, source, data):
        nonempty(source)
        require(type(data) is bytes and data)
        return dict(source=source, sha256=put(self.objects, data))

    def claim(self, claim_id):
        data = (self.run / "claims.tsv").read_bytes()
        self.claim_row(data, claim_id)
        return dict(claim_id=claim_id, table=put(self.objects, data))

    @staticmethod
    def claim_row(data, claim_id):
        nonempty(claim_id)
        header, *rows = data.decode().splitlines()
        require(header == "claim_id\tstatus\tclaim\tevidence\tnote")
        matches = [line.split("\t") for line in rows if line.split("\t")[0] == claim_id]
        require(len(matches) == 1 and len(matches[0]) == 5)
        return matches[0]

    def directory(self, route):
        require(route in ROUTES)
        return self.root / route[1:]

    def check(self, row, route, prior):
        require(set(row) == {"route", "author", "text", "target", "evidence", "claim", "corrects"})
        require(row["route"] == route)
        nonempty(row["author"], row["text"])
        self.check_target(row["target"])
        require(type(row["evidence"]) is list)
        for item in row["evidence"]:
            require(set(item) == {"source", "sha256"})
            nonempty(item["source"])
            require(get(self.objects, item["sha256"]))
        claim = row["claim"]
        if claim is not None:
            require(set(claim) == {"table", "claim_id"})
            self.claim_row(get(self.objects, claim["table"]), claim["claim_id"])
        if prior is not None:
            require(all(row[field] == prior[field] for field in ("author", "target", "claim")))

    def history(self, route, key):
        directory = self.directory(route)
        chain = []
        while key is not None:
            row = record(directory, key)
            chain.append(row)
            key = row["corrects"]
        require(chain)
        prior = None
        for row in reversed(chain):
            self.check(row, route, prior)
            prior = row
        return chain[::-1]

    def submit(self, route, role, author, target, text, evidence=(), claim=None, corrects=None):
        directory = self.directory(route)
        require(role == route.split("/")[-1])
        row = dict(route=route, author=author, target=target, text=text,
                   evidence=list(evidence), claim=claim, corrects=corrects)
        prior = None if corrects is None else self.history(route, corrects)[-1]
        self.check(row, route, prior)
        return put(directory, encode(row))

    def verify(self):
        for path in self.root.rglob("*"):
            require(not path.is_symlink())
            if path.is_dir():
                continue
            if path.parent == self.objects:
                get(self.objects, path.name)
            elif path.parent == self.revisions:
                self.revision(path.name)
            else:
                self.history("/" + path.parent.relative_to(self.root).as_posix(), path.name)

    def index(self):
        self.verify()
        for route in sorted(ROUTES):
            for path in sorted(self.directory(route).glob("*")):
                row = self.history(route, path.name)[-1]
                yield dict(route=route, submission=path.name, claim=row["claim"], **row["target"])


class Notebook:
    """Owner-local directory outside the shared run. No implicit submission."""
    def __init__(self, archive, directory):
        self.archive = archive
        self.directory = Path(directory).resolve()
        require(not self.directory.is_relative_to(archive.run))
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(self.directory.stat().st_mode & 0o077 == 0)

    def note(self, agent, target, text):
        nonempty(agent, text)
        self.archive.check_target(target)
        return put(self.directory, encode(dict(agent=agent, target=target, text=text)))

    def inspect(self, key):
        row = record(self.directory, key)
        self.archive.check_target(row["target"])
        nonempty(row["agent"], row["text"])
        return row

    def file_observation(self, key, route, public_text):
        row = self.inspect(key)
        return self.archive.submit(route, "agent", row["agent"], row["target"], public_text)
