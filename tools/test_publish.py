"""Offline publication checks using the current mod set and an in-memory GitHub stub."""
import copy
from dataclasses import replace
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import unquote
from zipfile import ZipFile

import publish as p


class GitHub:
    sha = "1" * 40

    def __init__(self):
        self.releases = []
        self.uploads = 0
        self.corrupt = False
        self.fail_at = None
        self.head = self.sha

    def api(self, verb, path, data=None, upload=False):
        if verb == "GET" and path.startswith("/releases?"):
            return copy.deepcopy(self.releases)
        if verb == "GET" and path == "/branches/main":
            return {"commit": {"sha": self.head}}
        if verb == "POST" and path == "/releases":
            self.releases.insert(0, dict(data, id=len(self.releases)+1, assets=[]))
            return copy.deepcopy(self.releases[0])
        current = self.releases[0]
        if verb == "GET" and path == "/releases/" + str(current["id"]):
            return copy.deepcopy(current)
        if verb == "POST" and upload:
            self.uploads += 1
            if self.uploads == self.fail_at:
                raise RuntimeError("interrupted upload")
            a = dict(name=unquote(path.split("name=")[1]), size=len(data),
                     digest="sha256:" + hashlib.sha256(data).hexdigest(), state="uploaded")
            current["assets"].append(a)
            if self.corrupt:
                current["assets"][0]["size"] += 1
            return copy.deepcopy(a)
        if verb == "PATCH" and path == "/releases/" + str(current["id"]):
            current.update(data)
            return copy.deepcopy(current)
        raise AssertionError((verb, path))


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.builds = p.inventory(p.ROOT / "mods")

    def setUp(self):
        self.gh = GitHub()
        fake = patch.object(p, "api", self.gh.api)
        fake.start()
        self.addCleanup(fake.stop)

    def test_all_then_no_changes(self):
        p.publish(self.builds, self.gh.sha)
        self.assertEqual(self.gh.uploads, 6)
        self.assertFalse(self.gh.releases[0]["draft"])
        p.publish(self.builds, self.gh.sha)
        self.assertEqual(len(self.gh.releases), 1)
        self.assertEqual(self.gh.uploads, 6)

    def test_only_newer(self):
        p.publish(self.builds, self.gh.sha)
        change = self.builds[0]
        self.gh.releases[0]["assets"].pop(0)
        self.assertEqual(p.changed(self.builds, self.gh.releases), [change])
        self.assertGreater(p.parse("Draftstone-1.21.1-neoforge-1.0.0-beta.16.jar")[2],
                           p.parse("Draftstone-1.21.1-neoforge-1.0.0-beta.9.jar")[2])

    def test_reject_same_version_conflict(self):
        p.publish(self.builds, self.gh.sha)
        with self.assertRaises(ValueError):
            p.changed([replace(self.builds[0],digest="a"*64)], self.gh.releases)

    def test_failed_release_stays_draft_and_resumes(self):
        self.gh.fail_at = 3
        with self.assertRaises(RuntimeError):
            p.publish(self.builds, self.gh.sha)
        self.assertTrue(self.gh.releases[0]["draft"])
        self.assertEqual(len(self.gh.releases[0]["assets"]), 2)
        p.publish(self.builds, self.gh.sha)
        self.assertEqual(len(self.gh.releases[0]["assets"]), 6)
        self.assertFalse(self.gh.releases[0]["draft"])

    def test_corruption(self):
        self.gh.corrupt = True
        with self.assertRaises(ValueError):
            p.publish(self.builds, self.gh.sha)
        self.assertTrue(self.gh.releases[0]["draft"])

    def test_stale_commit(self):
        self.gh.head = "2" * 40
        p.publish(self.builds, self.gh.sha)
        self.assertEqual(self.gh.uploads, 0)

    def test_block_source_and_unknown_files(self):
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / self.builds[0].path.name
            with ZipFile(bad, "w") as z:
                z.writestr("META-INF/example-sources.zip", b"")
            with self.assertRaisesRegex(ValueError, "development"):
                p.inspect(bad)
            with self.assertRaisesRegex(ValueError, "Unknown filename"):
                p.inspect(Path(d) / "other.jar")


if __name__ == "__main__":
    unittest.main()
