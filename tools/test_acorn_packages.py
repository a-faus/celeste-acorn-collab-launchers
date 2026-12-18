"""Validate Acorn official packages and every direct-start module."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "public-site"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-zip", required=True, type=Path)
    parser.add_argument("--update-yaml", required=True, type=Path)
    args = parser.parse_args()
    import yaml

    with zipfile.ZipFile(args.source_zip) as source:
        source_mod = yaml.safe_load(source.read("everest.yaml"))[0]
        source_names = set(source.namelist())
    catalog = yaml.safe_load(args.update_yaml.read_text(encoding="utf-8"))
    manifest = json.loads((SITE / "acorn-package-manifest.json").read_text(encoding="utf-8"))
    runtime = json.loads((SITE / "package-manifest.json").read_text(encoding="utf-8"))["everestRuntime"]
    runtime_archive = SITE / runtime["chunks"][0]["url"].removeprefix("./")
    assert runtime["version"] == "1.6771.0"
    assert runtime_archive.is_file() and runtime_archive.stat().st_size == runtime["bytes"]
    assert manifest["source"] == "https://gamebanana.com/mods/727812"
    assert manifest["requiredModCount"] == len(manifest["requiredMods"]) + 1

    expected_deps = [(dep["Name"], str(dep["Version"])) for dep in source_mod.get("Dependencies", []) if dep["Name"].casefold() != "everest"]
    packages = manifest["requiredMods"]
    assert packages[0]["name"] == source_mod["Name"] == "AcornCollab"
    assert [(pkg["name"], pkg["minimumVersion"]) for pkg in packages[1:]] == expected_deps
    assert len(packages) == len(expected_deps) + 1
    assert not any(pkg["name"].casefold() == "everest" for pkg in packages)
    assert len({pkg["file"].casefold() for pkg in packages}) == len(packages)
    for pkg in packages:
        update = catalog[pkg["name"]]
        assert pkg["url"] == update["URL"] and "/mmdl/" in pkg["url"]
        assert re.match(r"https://filecache\d+\.gamebanana\.com/", pkg["downloadUrl"])
        assert pkg["version"] == str(update["Version"])
        assert pkg["size"] == int(update["Size"])
        assert pkg["xxHash"] == update["xxHash"][0].lower()
        assert re.fullmatch(r"[0-9a-f]{16}", pkg["xxHash"])

    maps = manifest["maps"]
    assert len(maps) == 22
    assert sum(1 for item in maps.values() if item["type"] == "lobby") == 1
    assert sum(1 for item in maps.values() if item["type"] == "map") == 21
    assert maps["lobby"]["sid"] == "AcornCollab/0-Lobbies/tree"
    for key, item in maps.items():
        assert f"Maps/{item['sid']}.bin" in source_names
        module = item["module"]
        path = SITE / module["url"].removeprefix("./")
        assert module["file"] == "MapAutoStart.zip"
        assert path.is_file() and path.stat().st_size == module["size"]
        assert sha256_file(path) == module["sha256"]
        with zipfile.ZipFile(path) as archive:
            assert set(archive.namelist()) == {"everest.yaml", "PublicMapLauncher.dll"}
            dll = archive.read("PublicMapLauncher.dll")
            assert b"PublicMapLauncher.MapSID" in dll
            assert item["sid"].encode("utf-8") in dll or item["sid"].encode("utf-16le") in dll

    boot = (SITE / "public-boot.mjs").read_text(encoding="utf-8")
    assert "const MODE = 'acorn-collab'" in boot
    assert "const fetchUrl = pkg.downloadUrl || pkg.url" in boot
    assert "selectedMap?.module" in boot
    saves = (SITE / "shared-saves.mjs").read_text(encoding="utf-8")
    assert "'acorn-collab'" in saves
    native = (SITE / "_framework" / "dotnet.native.acorn-collab-v1.js").read_text(encoding="utf-8")
    loader = (SITE / "_framework" / "dotnet-vanilla.js").read_text(encoding="utf-8")
    assert 'installSaveRouting("acorn-collab")' in native
    assert "dotnet.native.acorn-collab-v1.js" in loader
    assert "no separate Gym folder" in (SITE / "index.html").read_text(encoding="utf-8")
    print(f"PASS: {len(packages)} official archive packages, 22 direct starts, Everest {runtime['version']}.")
    print(f"Official Acorn mod download size: {sum(pkg['size'] for pkg in packages):,} bytes.")


if __name__ == "__main__":
    main()
