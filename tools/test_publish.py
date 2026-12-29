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
        # Model the existing public betas without publishing them as new releases.
        assets = [dict(name=b.path.name, digest="sha256:" + b.digest, state="uploaded")
                  for b in self.builds if (b.mod, b.version) in p.LEGACY_INVENTORY]
        self.gh.releases.append(dict(tag_name="legacy", draft=False, prerelease=False, assets=assets))
        self.new_count = len(self.builds) - len(assets)
        fake = patch.object(p, "api", self.gh.api)
        fake.start()
        self.addCleanup(fake.stop)

    def test_all_then_no_changes(self):
        p.publish(self.builds, self.gh.sha)
        self.assertEqual(self.gh.uploads, self.new_count)
        self.assertFalse(self.gh.releases[0]["draft"])
        p.publish(self.builds, self.gh.sha)
        self.assertEqual(len(self.gh.releases), 2)
        self.assertEqual(self.gh.uploads, self.new_count)

    def test_farming_valley_optional_until_first_release(self):
        import shutil
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            for build in self.builds:
                if build.mod in p.REQUIRED:
                    shutil.copyfile(build.path, base / build.path.name)
            core = p.inventory(base)
            self.assertEqual(len(core), 6)
            p.publish(core, self.gh.sha)
            before = self.gh.uploads
            name = "FarmingValley-1.21.1-neoforge-1.0.0.jar"
            with ZipFile(base / name, "w") as jar:
                jar.writestr("META-INF/neoforge.mods.toml",
                    '[[mods]]\nmodId="farmingvalley"\nversion="1.0.0"\n' +
                    "".join('[[dependencies.farmingvalley]]\nmodId="' + dep +
                        '"\ntype="required"\nversionRange="[1.21.1]"\n'
                        for dep in ("minecraft", "neoforge", "meadowmarket", "draftstone")))
            seven = p.inventory(base)
            self.assertEqual([x.mod for x in p.changed(seven, self.gh.releases)], ["farmingvalley"])
            self.gh.head = "2" * 40
            p.publish(seven, self.gh.head)
            self.assertEqual(self.gh.uploads, before + 1)
            (base / core[0].path.name).unlink()
            with self.assertRaisesRegex(ValueError, "Missing mods"):
                p.inventory(base)

    def new_mod(self, base, label="NewOrchard", mid="neworchard", version="1.0.0"):
        path = base / f"{label}-1.21.1-neoforge-{version}.jar"
        with ZipFile(path, "w") as jar:
            jar.writestr("META-INF/neoforge.mods.toml",
                f'[[mods]]\nmodId="{mid}"\nversion="{version}"\n' +
                "".join(f'[[dependencies.{mid}]]\nmodId="{dep}"\ntype="required"\nversionRange="{bound}"\n'
                        for dep, bound in (("minecraft", "[1.21.1]"), ("neoforge", "[21.1.0,21.2)"))))
        return path

    def test_discover_and_publish_new_shared_mod_then_update(self):
        import shutil
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            for build in self.builds:
                if build.mod in p.REQUIRED:
                    shutil.copyfile(build.path, base / build.path.name)
            p.publish(p.inventory(base), self.gh.sha)
            for i, ver in enumerate(["1.0.0", "1.1.0"], 2):
                new = self.new_mod(base, version=ver)
                self.gh.head = str(i) * 40
                batch = p.inventory(base)
                updates = p.changed(batch, self.gh.releases)
                self.assertEqual([(b.mod, b.version) for b in updates], [("neworchard", ver)])
                p.publish(batch, self.gh.head)
                self.assertEqual([a["name"] for a in self.gh.releases[0]["assets"]], [new.name])
                self.assertEqual(p.changed(batch, self.gh.releases), [])
            alias = self.new_mod(base, label="Neworchard", version="1.2.0")
            with self.assertRaisesRegex(ValueError, "spelling"):
                p.inventory(base)
            with self.assertRaisesRegex(ValueError, "spelling"):
                p.changed([p.inspect(alias)], self.gh.releases)

    def test_bad_extra_names_and_identity(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError, "metadata disagree"):
                p.inspect(self.new_mod(Path(d), mid="not_ours"))
        for prefix in ("New-Orchard", "1bad", "../Inside", "LDLib2", "Minecraft", "quality_food", "a" * 65):
            self.assertIsNone(p.parse(prefix + "-1.21.1-neoforge-1.0.0.jar"))

    def test_numeric_project_versions(self):
        with tempfile.TemporaryDirectory() as d:
            for v in ("0.0.1", "1.0.0", "1.0.1", "1.2.1", "20.10.99"):
                self.assertEqual(p.inspect(self.new_mod(Path(d), version=v)).version, v)
            for v in ("1", "1.0", "1.2.3.4", "01.2.3", "1.02.3", "1.2.03", "1.0.0+build",
                      "1.0.0-beta.30", "1.0.1-rc.1", "2.0.0-alpha", "3.0.0-dev.1"):
                with self.subTest(version=v), self.assertRaisesRegex(ValueError, "X.Y.Z"):
                    p.inspect(self.new_mod(Path(d), version=v))

    def test_beta_upgrade_and_exact_inventory_exceptions(self):
        with tempfile.TemporaryDirectory() as d:
            for (mid, v), digest in p.LEGACY_INVENTORY.items():
                prefix = p.MODS[mid]
                old = self.new_mod(Path(d), prefix, mid, v)
                with self.assertRaisesRegex(ValueError, "X.Y.Z"):
                    p.inspect(old)  # Correct name and metadata, different bytes.
                prior = p.Build(mid, v, p.parse(old.name)[2], old, digest, old.stat().st_size)
                public = [dict(draft=False, prerelease=False, assets=[
                    dict(name=old.name, digest="sha256:" + digest, state="uploaded")])]
                self.assertEqual(p.changed([prior], public), [])
                with self.assertRaisesRegex(ValueError, "X.Y.Z"):
                    p.changed([prior], [])
                stable = p.inspect(self.new_mod(Path(d), prefix, mid, "1.0.0"))
                self.assertEqual(p.changed([stable], public), [stable])

    def test_living_legends_reuses_original_identity(self):
        current = next(b for b in self.builds if b.mod == "legendaryarsenal")
        notes = p.release_notes([current])
        self.assertIn(f"**LivingLegends {current.version}** · client and server", notes)
        self.assertIn(current.path.name, notes)
        self.assertEqual(p.parse(current.path.name)[0], "legendaryarsenal")
        for label in ("LivingLegends", "livinglegends", "LIVINGLEGENDS"):
            path = Path(f"{label}-1.21.1-neoforge-3.6.1.jar")
            self.assertIsNone(p.parse(path.name))
            with self.assertRaisesRegex(ValueError, "mod ID legendaryarsenal"):
                p.inspect(path)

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
        self.assertEqual(len(self.gh.releases[0]["assets"]), self.new_count)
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
