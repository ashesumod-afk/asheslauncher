"""Publish changed Arsenal JARs. Validate locally with python3 -I tools/publish.py --check."""
from dataclasses import dataclass
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import sys
import tomllib
from urllib.parse import quote
from zipfile import ZipFile

REPO = "ashesumod-afk/asheslauncher"
ROOT = Path(__file__).resolve().parents[1]
MODS = {
    "legendaryarsenal": "LegendaryArsenal",
    "meadowmarket": "MeadowMarket",
    "draftstone": "Draftstone",
    "lootstudio": "LootStudio",
    "customanvils": "CustomAnvils",
    "builderschecklist": "BuildersChecklist",
    "farmingvalley": "FarmingValley",
}
REQUIRED = set(MODS) - {"farmingvalley"}
# Built-in spellings, compatibility exceptions and ordering are stable.
# Additional shared projects use their NeoForge ID as the filename prefix
# (case is preserved for display). Never infer projects from dependencies.
PREFIX = re.compile(r"[A-Za-z][A-Za-z0-9_]{1,63}")
RESERVED = {"livinglegends", "ldlib2", "minecraft", "neoforge", "forge", "java", "quality_food",
            "cloth_config", "cloth_config2", "fabricloader", "con", "aux", "prn", "nul"}
ORDER = {"dev": -5, "snapshot": -5, "alpha": -4, "a": -4, "beta": -3,
         "b": -3, "pre": -2, "rc": -1, None: 0}
VERSION = re.compile(
    r"([0-9]+(?:[.][0-9]+)*)(?:[.-]?(dev|snapshot|alpha|a|beta|b|rc|pre)"
    r"([.-]?[0-9]+(?:[.-][0-9]+)*)?)?(?:[+][A-Za-z0-9.-]+)?", re.I)
# Keep the historical parser above for ordering, including beta -> 1.0.0.
NEW_VERSION = re.compile(r"(?:0|[1-9][0-9]*)(?:[.](?:0|[1-9][0-9]*)){2}")
# These exact, already published files may remain in mods/ during migration.
# Neither is eligible for a new upload, even if a public asset disappears.
LEGACY_INVENTORY = {
    ("meadowmarket", "1.0.0-beta.29"): "734b1df7f948d359c7608db932fe790f9a7632f8cd9200a04b6dad8da7e68755",
    ("draftstone", "1.0.0-beta.16"): "4bc2332883ec8f73615889cc84669b4b44720ae66e08ffd1f87b996f1379deb6",
}
MAX = 512 * 1024**2


def require(ok, message):
    if not ok:
        raise ValueError(message)


def numbers(s):
    parts = [int(x) for x in re.findall("[0-9]+", s or "")]
    while parts and not parts[-1]:
        parts.pop()
    return tuple(parts)


def parse(name):
    for mid, prefix in MODS.items():
        left, right = prefix + "-1.21.1-neoforge-", ".jar"
        if mid == "lootstudio":
            left, right = prefix + "-", "-neoforge-1.21.1.jar"
        if name.startswith(left) and name.endswith(right):
            version = name[len(left):-len(right)]
            m = VERSION.fullmatch(version.lower())
            if m and len(version) <= 96:
                return mid, version, (numbers(m[1]), ORDER[m[2]], numbers(m[3]))
    prefix, sep, suffix = name.partition("-1.21.1-neoforge-")
    mid = prefix.lower()
    if (sep and PREFIX.fullmatch(prefix) and mid not in MODS and mid not in RESERVED
            and suffix.endswith(".jar")):
        version = suffix[:-4]
        m = VERSION.fullmatch(version.lower())
        if m and len(version) <= 96:
            return mid, version, (numbers(m[1]), ORDER[m[2]], numbers(m[3]))
    return None


@dataclass(frozen=True)
class Build:
    mod: str
    version: str
    order: tuple
    path: Path
    digest: str
    size: int


def require_new_version(mid, version):
    require(NEW_VERSION.fullmatch(version),
            f"{mid} {version} needs an X.Y.Z version such as 1.0.1 in the filename and NeoForge metadata.")


def inspect(path):
    require(path.name.partition("-")[0].lower() != "livinglegends",
            "LivingLegends keeps mod ID legendaryarsenal. Use LegendaryArsenal-1.21.1-neoforge-X.Y.Z.jar.")
    ident = parse(path.name)
    require(ident, "Unknown filename " + path.name)
    mid, version, order = ident
    require(not path.is_symlink() and path.is_file(), "Expected an ordinary JAR")
    size = path.stat().st_size
    require(0 < size <= MAX, "Invalid JAR size")
    with ZipFile(path) as jar:
        names = jar.namelist()
        require(len(names) == len(set(names)) and len(names) <= 32768, "Duplicate or excessive entries")
        require(sum(x.file_size for x in jar.infolist()) <= MAX, "Expansion too large")
        for entry in jar.infolist():
            n = entry.filename
            require(not n.startswith("/") and ".." not in n.split("/") and "\\" not in n,
                    "Unexpected JAR path")
            require((entry.external_attr >> 16) & 0o170000 != 0o120000, "Link inside JAR")
            require(not n.lower().endswith(("-sources.zip", ".java", ".pem", ".key", ".env")),
                    "Remove development files before shipping " + path.name)
        require(jar.testzip() is None, "JAR failed CRC check")
        meta = tomllib.loads(jar.read("META-INF/neoforge.mods.toml").decode("utf-8-sig"))
        mods = meta["mods"]
        require(len(mods) == 1 and mods[0]["modId"] == mid and mods[0]["version"] == version,
                "Filename and NeoForge metadata disagree for " + path.name)
        deps = {d["modId"]: d["versionRange"] for d in meta["dependencies"][mid]
                if d.get("type") == "required"}
        require(deps.get("minecraft") in ("[1.21.1]", "[1.21.1,1.21.2)", "1.21.1")
                and "neoforge" in deps, "Check Minecraft and NeoForge compatibility")
        if mid == "farmingvalley":
            require({"meadowmarket", "draftstone"} <= deps.keys(),
                    "Farming Valley requires Meadow Market and Draftstone")
    with path.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    if LEGACY_INVENTORY.get((mid, version)) != digest:
        require_new_version(mid, version)
    return Build(mid, version, order, path, digest, size)


def inventory(directory):
    require(directory.is_dir() and not directory.is_symlink(), "Missing mods directory")
    best = {}
    for path in sorted(directory.iterdir()):
        if path.name.startswith("."):
            continue
        b = inspect(path)
        old = best.get(b.mod)
        if old is not None and b.mod not in MODS:
            require(old.path.name.partition("-")[0] == b.path.name.partition("-")[0],
                    "Inconsistent project spelling for " + b.mod)
        if old is not None and b.order == old.order:
            require(old.digest == b.digest, "Ambiguous version of " + b.mod)
        if old is None or b.order > old.order:
            best[b.mod] = b
    require(REQUIRED <= best.keys(), "Missing mods " + str(sorted(REQUIRED - best.keys())))
    require(sum(b.size for b in best.values()) <= MAX, "Over the Arsenal Sync batch limit")
    extras = sorted(best.keys() - MODS.keys())
    require(len(extras) <= 42, "Too many shared projects for this Arsenal Sync channel")
    return [best[mid] for mid in [*MODS, *extras] if mid in best]


def api(method, endpoint, data=None, *, upload=False):
    host = "uploads.github.com" if upload else "api.github.com"
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "AshesLauncher/1",
               "Authorization": "Bearer " + os.environ["GH_TOKEN"],
               "X-GitHub-Api-Version": "2026-03-10"}
    if data is not None:
        if upload:
            headers["Content-Type"] = "application/octet-stream"
        else:
            headers["Content-Type"] = "application/json"
            data = json.dumps(data).encode()
    client = http.client.HTTPSConnection(host, timeout=300)
    try:
        client.request(method, "/repos/" + REPO + endpoint, data, headers)
        res = client.getresponse()
        body = res.read()
        if res.status != (201 if method == "POST" else 200):
            raise RuntimeError(f"GitHub {method} {endpoint} returned HTTP {res.status}. "
                               f"Request ID {res.getheader('X-GitHub-Request-Id')}")
        return json.loads(body)
    finally:
        client.close()


def history():
    result = []
    for page in range(1, 12):
        batch = api("GET", f"/releases?per_page=100&page={page}")
        require(len(result) + len(batch) <= 1000, "Too many releases for Arsenal Sync")
        result.extend(batch)
        if len(batch) < 100:
            return result
    raise RuntimeError("Incomplete release history")


def changed(builds, releases):
    published = {}
    for r in releases:
        if r["draft"] or r["prerelease"]:
            continue
        for a in r["assets"]:
            ident = parse(a["name"])
            if not ident or a["state"] != "uploaded":
                continue
            mid, _, order = ident
            if mid not in MODS:
                for build in builds:
                    if build.mod == mid:
                        require(build.path.name.partition("-")[0] == a["name"].partition("-")[0],
                                "Use the published filename spelling for " + mid)
            published.setdefault(mid, []).append((order, a.get("digest")))
    updates = []
    for b in builds:
        entries = published.get(b.mod, [])
        if not entries or b.order > max(k for k, _ in entries):
            require_new_version(b.mod, b.version)
            updates.append(b)
        elif b.order == max(k for k, _ in entries):
            require(all(d == "sha256:" + b.digest for k, d in entries if k == b.order),
                    "A published version has different bytes. Increase the version of " + b.mod)
        else:
            print("Keeping newer published build of", b.mod)
    return updates


def release_notes(builds):
    lines = ["Minecraft Java 1.21.1 · NeoForge 21.1.248 or compatible 21.1.x · Java 21",
             "", "Use LDLib2 2.2.53 for NeoForge 1.21.1 on clients and server.",
             "Builder’s Checklist is client-only and requires MineColonies and BlockUI.",
             "Close Minecraft before updating. Back up the world before replacing server mods.",
             "", "### Updated files", ""]
    for b in builds:
        target = "client only" if b.mod == "builderschecklist" else "client and server"
        label = "LivingLegends" if b.mod == "legendaryarsenal" else MODS.get(b.mod, b.path.name.partition("-")[0])
        lines.append(f"- **{label} {b.version}** · {target}")
    lines += ["", "### SHA-256", "", "```text"]
    lines += [b.digest + "  " + b.path.name for b in builds]
    return "\n".join(lines + ["```", ""])


def verify_assets(r, tag, rid, builds, draft=True, complete=True):
    require(r["id"] == rid and r["tag_name"] == tag and r["draft"] is draft and
            not r["prerelease"], "Unexpected release state")
    expected = {b.path.name: b for b in builds}
    names = set()
    for a in r["assets"]:
        name = a["name"]
        require(name in expected and name not in names, "Unexpected release asset")
        b = expected[name]
        require(a["state"] == "uploaded" and a["size"] == b.size and
                a.get("digest") == "sha256:" + b.digest, "Failed verification for " + name)
        names.add(name)
    require(not complete or names == set(expected), "Incomplete release")
    return names


def publish(builds, sha):
    require(re.fullmatch("[0-9a-f]{40}", sha), "Invalid commit")
    tag = "arsenal-" + sha[:12]
    releases = history()
    updates = changed(builds, releases)
    if not updates:
        print("All local versions are already published or superseded.")
        return
    require(len(releases) < 1000, "Release catalog limit reached")
    if api("GET", "/branches/main")["commit"]["sha"] != sha:
        print("Superseded by another commit. Run from current main if needed.")
        return
    draft = next((r for r in releases if r["tag_name"] == tag), None)
    if draft is None:
        draft = api("POST", "/releases", {
            "tag_name": tag, "target_commitish": sha,
            "name": "Arsenal · NeoForge 1.21.1 · " + sha[:8],
            "body": release_notes(updates), "prerelease": False, "draft": True})
    rid = int(draft["id"])
    endpoint = f"/releases/{rid}"
    require(draft.get("target_commitish") == sha, "Draft targets a different commit")
    present = verify_assets(draft, tag, rid, updates, complete=False)
    for b in updates:
        if b.path.name in present:
            continue
        print("Uploading", b.path.name, b.size, flush=True)
        data = b.path.read_bytes()
        require(hashlib.sha256(data).hexdigest() == b.digest, "Changed file")
        asset = api("POST", endpoint + "/assets?name=" + quote(b.path.name, safe=""),
                    data, upload=True)
        require(asset.get("digest") == "sha256:" + b.digest, "GitHub digest mismatch")
    verify_assets(api("GET", endpoint), tag, rid, updates)
    require(api("GET", "/branches/main")["commit"]["sha"] == sha,
            "Main changed during upload. Left a draft for review.")
    require(changed(builds, history()) == updates,
            "Release history changed during upload. Review the draft.")
    result = api("PATCH", endpoint, {"draft": False, "prerelease": False, "make_latest": "true"})
    verify_assets(result, tag, rid, updates, draft=False)
    url = f"https://github.com/{REPO}/releases/tag/{tag}"
    print("Published", url)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(f"[Published {len(updates)} verified JARs]({url})\n\n" + release_notes(updates))


if __name__ == "__main__":
    builds = inventory(ROOT / "mods")
    for item in builds:
        print(item.digest, item.path.name)
    if sys.argv[1:] != ["--check"]:
        require(len(sys.argv) == 1 and os.getenv("GITHUB_ACTIONS") == "true" and
                os.getenv("GITHUB_REPOSITORY") == REPO and os.getenv("GITHUB_REF") == "refs/heads/main"
                and os.getenv("GITHUB_EVENT_NAME") in ("push", "workflow_dispatch"),
                "Publication runs on main in GitHub Actions. Use --check for offline validation.")
        publish(builds, os.environ["GITHUB_SHA"])
