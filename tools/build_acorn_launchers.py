"""Build direct-start Acorn Collab lobby and map launch modules."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from hashlib import sha256
from pathlib import Path

SOURCE_URL = "https://gamebanana.com/mods/727812"
LOBBY_SID = "AcornCollab/0-Lobbies/tree"
RUNTIME_VERSION = "1.6771.0"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def semver(value: str) -> tuple[int, ...]:
    return tuple(int(item) for item in re.findall(r"\d+", str(value))) or (0,)


def cors_download_url(source_url: str) -> str:
    """Resolve the final CORS-enabled GameBanana file-cache URL."""
    opener = urllib.request.build_opener(_NoRedirect())
    current = source_url
    headers = {
        "Origin": "https://a-faus.github.io",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125 Safari/537.36",
    }
    for _ in range(6):
        request = urllib.request.Request(current, method="HEAD", headers=headers)
        try:
            response = opener.open(request, timeout=30)
        except urllib.error.HTTPError as error:
            response = error
        if response.code in {301, 302, 303, 307, 308}:
            location = response.headers.get("Location")
            if not location:
                break
            current = urllib.parse.urljoin(current, location)
            continue
        host = urllib.parse.urlparse(current).hostname or ""
        allowed_origin = response.headers.get("Access-Control-Allow-Origin")
        if response.code == 200 and re.fullmatch(r"filecache\d+\.gamebanana\.com", host) and allowed_origin in {"*", "https://a-faus.github.io"}:
            return current
        break
    raise ValueError(f"No CORS-enabled official download URL for {source_url}")


def make_map_records(source_zip: Path) -> list[dict]:
    with zipfile.ZipFile(source_zip) as source:
        names = [name for name in source.namelist() if name.startswith("Maps/AcornCollab/") and name.lower().endswith(".bin")]
    if f"Maps/{LOBBY_SID}.bin" not in names:
        raise ValueError("The Acorn archive does not contain its expected tree lobby.")
    records = [{"key": "lobby", "label": "Lobby", "type": "lobby", "sid": LOBBY_SID}]
    used = {"lobby"}
    for path in sorted(names, key=str.casefold):
        if "/0-Lobbies/" in path:
            continue
        filename = Path(path).stem
        key = re.sub(r"[^a-z0-9]+", "-", filename.casefold()).strip("-")
        if not key or key in used:
            raise ValueError(f"Acorn map has a duplicate or invalid key: {path}")
        used.add(key)
        records.append({
            "key": key,
            "label": filename.replace("_", " "),
            "type": "map",
            "sid": path.removeprefix("Maps/").removesuffix(".bin"),
        })
    return records


def build_manifest(source_zip: Path, update_yaml: Path) -> dict:
    import yaml

    updates = yaml.safe_load(update_yaml.read_text(encoding="utf-8"))
    with zipfile.ZipFile(source_zip) as source:
        mod = yaml.safe_load(source.read("everest.yaml"))[0]
    packages = []
    dependencies = [dict(Name=mod["Name"], Version=mod["Version"]), *mod.get("Dependencies", [])]
    seen = set()
    for dependency in dependencies:
        name = dependency["Name"]
        minimum = str(dependency["Version"])
        if name.casefold() == "everest" or name.casefold() in seen:
            continue
        seen.add(name.casefold())
        update = updates.get(name)
        if not update:
            raise ValueError(f"No official Everest catalog entry exists for {name}.")
        version = str(update["Version"])
        if semver(version) < semver(minimum):
            raise ValueError(f"{name} {version} is below the Acorn minimum {minimum}.")
        hashes = update.get("xxHash", [])
        if int(update["Size"]) <= 0 or len(hashes) != 1 or not re.fullmatch(r"[0-9a-fA-F]{16}", hashes[0]):
            raise ValueError(f"The official catalog record for {name} is incomplete.")
        packages.append({
            "id": f"acorn-{re.sub(r'[^a-z0-9]+', '-', name.casefold()).strip('-')}-{version}",
            "name": name,
            "file": f"{name}.zip",
            "label": name,
            "version": version,
            "minimumVersion": minimum,
            "url": update["URL"],
            "downloadUrl": cors_download_url(update["URL"]),
            "size": int(update["Size"]),
            "xxHash": hashes[0].lower(),
        })
    return {
        "version": "acorn-collab-launchers-v1",
        "source": SOURCE_URL,
        "runtimeVersion": RUNTIME_VERSION,
        "requiredModCount": len(packages) + 1,
        "requiredMods": packages,
        "maps": {item["key"]: item for item in make_map_records(source_zip)},
    }


def build_modules(dotnet: Path, project: Path, everest_dir: Path, output: Path, manifest: dict) -> None:
    output.mkdir(parents=True, exist_ok=True)
    everest_path = everest_dir.resolve()
    maps = manifest["maps"]
    for item in maps.values():
        result = subprocess.run([
            str(dotnet), "build", str(project), "--configuration", "Release", "--no-incremental",
            f"-p:EverestDir={everest_path}", f"-p:MapSID={item['sid']}",
        ], check=True, capture_output=True, text=True)
        dll = project.parent / "bin" / "Release" / "net10.0" / "PublicMapLauncher.dll"
        if not dll.is_file():
            raise FileNotFoundError(f"Build produced no launcher DLL for {item['sid']}\n{result.stdout}\n{result.stderr}")
        filename = f"MapAutoStart-{item['key']}.zip"
        path = output / filename
        yaml_text = (
            "- Name: PublicMapLauncher\n"
            "  Version: 1.0.0\n"
            "  DLL: PublicMapLauncher.dll\n"
            "  Dependencies:\n"
            "    - Name: Everest\n"
            "      Version: 1.0.0\n"
        )
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            archive.writestr("everest.yaml", yaml_text)
            archive.write(dll, "PublicMapLauncher.dll")
        with zipfile.ZipFile(path) as archive:
            if archive.testzip():
                raise ValueError(f"Corrupt map-start module {filename}")
        data = path.read_bytes()
        item["module"] = {
            "id": f"acorn-start-{item['key']}-v1",
            "file": "MapAutoStart.zip",
            "label": f"{item['label']} start module",
            "url": f"./mods/{filename}",
            "size": len(data),
            "sha256": sha256(data).hexdigest(),
        }
        print(f"Built {item['label']} direct start for {item['sid']}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-zip", required=True, type=Path)
    parser.add_argument("--update-yaml", required=True, type=Path)
    parser.add_argument("--dotnet", required=True, type=Path)
    parser.add_argument("--everest-dir", required=True, type=Path)
    parser.add_argument("--public-site", required=True, type=Path)
    args = parser.parse_args()
    project = Path(__file__).resolve().parent / "map-autostart" / "PublicMapLauncher.csproj"
    manifest = build_manifest(args.source_zip, args.update_yaml)
    build_modules(args.dotnet, project, args.everest_dir, args.public_site / "mods", manifest)
    path = args.public_site / "acorn-package-manifest.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    total = sum(item["size"] for item in manifest["requiredMods"])
    print(f"Official Acorn archives: {len(manifest['requiredMods'])}, {total:,} bytes; maps including lobby: {len(manifest['maps'])}")
    print(f"Manifest: {path}")


if __name__ == "__main__":
    main()
