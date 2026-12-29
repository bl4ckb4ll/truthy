from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from blackball.example import example, replay, PRIVATE, QUOTE
from truthy.annotations import ROUTES, Notebook, encode, put

ROUTE = "/dispute/human"


class Protocol(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.archive, self.ids = example(self.folder)
        self.row = self.archive.history(ROUTE, self.ids["dispute"])[0]
        self.target = self.row["target"]

    def test_late(self):
        replay(self.archive, self.ids)
        self.assertEqual(len(list(self.archive.index())), 3)

    def test_routes(self):
        self.assertEqual(len(ROUTES), 8)
        for route in ROUTES:
            role = route.split("/")[-1]
            args = (route, role, "me", self.target, "yes")
            key = self.archive.submit(*args)
            self.assertEqual(key, self.archive.submit(*args))
            self.assertEqual(self.archive.history(route, key)[0]["text"], "yes")
            with self.assertRaises(ValueError):
                self.archive.submit(route, "agent" if role == "human" else "human", *args[2:])
        for route in ("/agree/user", "/dispute/human/", "/../human", "/draft/agent"):
            with self.assertRaises(ValueError):
                self.archive.submit(route, "human", "me", self.target, "yes")

    def test_anchors(self):
        for change in (dict(revision=self.ids["replacement"]), dict(start=-1),
                       dict(start=870), dict(quote="Shorris"), dict(end=926.0),
                       dict(revision="../../claims.tsv"), dict(quote="")):
            with self.assertRaises(ValueError):
                self.archive.submit(ROUTE, "human", "me", self.target | change, "why")

    def test_repeated_unicode(self):
        key = self.archive.publish("a", "b", "c", "d", "π π".encode())
        self.assertEqual(self.archive.select(key, 3, "π")["end"], 5)
        with self.assertRaises(ValueError):
            self.archive.select(key, 2, "π")
        with self.assertRaises(ValueError):
            self.archive.publish("different", "b", "c", "d", b"x", key)

    def test_forged_corrections(self):
        target = self.archive.select(self.ids["replacement"], 0, "What")
        for change in (dict(author="other"), dict(target=target), dict(claim=None)):
            forged = self.row | dict(corrects=self.ids["dispute"]) | change
            key = put(self.archive.directory(ROUTE), encode(forged))
            with self.assertRaises(ValueError):
                self.archive.history(ROUTE, key)

    def test_move(self):
        put(self.archive.directory("/agree/agent"), encode(self.row))
        with self.assertRaises(ValueError):
            self.archive.verify()

    def test_private(self):
        notes = Notebook(self.archive, self.folder / "private")
        key = next(notes.directory.iterdir()).name
        self.assertEqual(notes.inspect(key)["text"], PRIVATE)
        for path in self.archive.run.rglob("*"):
            if path.is_file():
                self.assertNotIn(PRIVATE.encode(), path.read_bytes())
                self.assertNotIn(key.encode(), path.read_bytes())
        with self.assertRaises(ValueError):
            notes.file_observation(key, ROUTE, "impersonate")
        with self.assertRaises(ValueError):
            Notebook(self.archive, self.archive.run / "private")

    def test_claim_reuse(self):
        table = self.archive.run / "claims.tsv"
        table.write_bytes(table.read_bytes().replace(QUOTE.encode(), b"Different"))
        self.archive.verify()
        self.assertNotEqual(self.row["claim"], self.archive.claim("occupation"))
        table.write_bytes(table.read_bytes() * 2)
        with self.assertRaises(ValueError):
            self.archive.claim("occupation")

    def test_corruption(self):
        for path in (self.archive.objects / self.row["evidence"][0]["sha256"],
                     self.archive.revisions / self.ids["original"],
                     self.archive.objects / self.row["claim"]["table"],
                     self.archive.objects / self.archive.revision(self.ids["original"])["body"],
                     self.archive.directory(ROUTE) / self.ids["dispute"]):
            data = path.read_bytes()
            path.write_bytes(data + b"!")
            with self.assertRaises(ValueError):
                self.archive.history(ROUTE, self.ids["correction"])
            path.unlink()
            with self.assertRaises(FileNotFoundError):
                self.archive.history(ROUTE, self.ids["correction"])
            path.write_bytes(data)
