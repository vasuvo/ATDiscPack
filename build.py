"""Build the ATDisc server resource packs from pinned upstream downloads.

Java: vane's official pack + ValhallaMMO's default pack, merged into one zip that vane distributes
(vane sends its pack with replace=true, so a second pack can't be sent alongside it).
Bedrock: ValhallaMMO's community Geyser pack (.mcpack) and its Geyser item mappings, copied out as-is.

Usage: python build.py <version>      -> dist/ATDiscPack-<version>.zip, dist/ValhallaMMObedrock.mcpack,
                                         dist/ValhallaMMOmappings.json, and prints the Java pack's SHA-1.
Every download is checked against the SHA-1 pinned below; change both together when upstream updates.
"""
import hashlib
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

SOURCES = {
    "vane": (
        "https://oddlama.github.io/vane/resourcepacks/v1.23.0.zip",
        "47fbb80bd47347d8d5afa9baaf296930b6668174",
    ),
    "valhalla": (
        "https://github.com/user-attachments/files/22643432/ValhallaMMO_1.21.4%2B.zip",
        "9ad5df64c86f0d5f1636e8a2bb8922dba6055b27",
    ),
    "valhalla_geyser": (
        "https://github.com/user-attachments/files/18331632/ValhallaMMO_Geyser.zip",
        "9b291c59a0e1eb9ba60ef88ea276063918899399",
    ),
}

# Formats 69-97 cover the 26.x clients vane 1.23.0 targets (ATDisc runs 26.3). ValhallaMMO's own
# pack.mcmeta only claims 46-64, but its plugin maps 26.x servers to this same pack.
PACK_MCMETA = {
    "pack": {
        "description": "ATDisc: vane + ValhallaMMO",
        "min_format": 69,
        "max_format": 97,
    }
}

FIXED_TIME = (2026, 1, 1, 0, 0, 0)  # constant timestamps -> same input gives the same SHA-1
OWN_FILES = {"pack.mcmeta"}


def fetch(name: str) -> bytes:
    url, sha1 = SOURCES[name]
    data = urllib.request.urlopen(url).read()
    got = hashlib.sha1(data).hexdigest()
    if got != sha1:
        sys.exit(f"{name}: SHA-1 {got} != pinned {sha1} ({url})")
    return data


def files(zip_bytes: bytes) -> dict[str, bytes]:
    z = zipfile.ZipFile(io.BytesIO(zip_bytes))
    return {n: z.read(n) for n in z.namelist() if not n.endswith("/")}


def main() -> None:
    version = sys.argv[1] if len(sys.argv) > 1 else sys.exit("usage: python build.py <version>")
    dist = Path(__file__).parent / "dist"
    dist.mkdir(exist_ok=True)

    vane = files(fetch("vane"))
    valhalla = files(fetch("valhalla"))

    merged: dict[str, bytes] = {}
    for source, content in (("vane", vane), ("valhalla", valhalla)):
        for name, data in content.items():
            if name in OWN_FILES:
                continue
            if name in merged and merged[name] != data:
                if name == "pack.png":
                    continue  # keep vane's icon
                sys.exit(f"conflict: {name} differs between packs ({source})")
            merged[name] = data
    merged["pack.mcmeta"] = (json.dumps(PACK_MCMETA, indent=2) + "\n").encode()

    out = dist / f"ATDiscPack-{version}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(merged):
            info = zipfile.ZipInfo(name, FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, merged[name])

    geyser = files(fetch("valhalla_geyser"))
    for name in ("ValhallaMMObedrock.mcpack", "ValhallaMMOmappings.json"):
        (dist / name).write_bytes(geyser[name])

    sha1 = hashlib.sha1(out.read_bytes()).hexdigest()
    print(f"{out.name}: {len(merged)} files, sha1 {sha1}")


if __name__ == "__main__":
    main()
