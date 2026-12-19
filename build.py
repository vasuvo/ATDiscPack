"""Build the ATDisc server resource packs from pinned upstream downloads.

Java: vane's official pack + ValhallaMMO's default pack, merged into one zip that vane distributes
(vane sends its pack with replace=true, so a second pack can't be sent alongside it).
Bedrock: ValhallaMMO's community Geyser pack (.mcpack) and its Geyser item mappings, copied out as-is.

Our own assets (assets/, e.g. the fishing overhaul's atdisc namespace from fishing/sync_art.py) are added on top;
they may not replace an upstream file. Item models atdisc:effect/<id> for ValhallaMMO's effects are made at build time
from the pictures of their font icons (fishing/effect_models.tsv, see effect_models()).

Usage: python build.py <version>      -> dist/ATDiscPack-<version>.zip, dist/ValhallaMMObedrock.mcpack,
                                         dist/ValhallaMMOmappings.json, and prints the Java pack's SHA-1.
       python build.py --local        -> dist/ATDiscPack-local.zip: only our own assets, for a local test client.
                                         Downloads nothing; load it on top of the server pack (or alone). The
                                         effect models take the author's icon pictures from the newest
                                         dist/ATDiscPack-<version>.zip, if there is one.
Every download is checked against the SHA-1 pinned below; change both together when upstream updates.
"""
import hashlib
import io
import json
import re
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
REPO = Path(__file__).parent
OWN_EXTRA = ["CREDITS-FISHING.md"]  # shipped in the pack root next to the assets they credit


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


def own_files() -> dict[str, bytes]:
    """Everything under assets/ plus the credit files, as pack paths."""
    out = {p.relative_to(REPO).as_posix(): p.read_bytes() for p in sorted((REPO / "assets").rglob("*")) if p.is_file()}
    for name in OWN_EXTRA:
        if (REPO / name).exists():
            out[name] = (REPO / name).read_bytes()
    return out


FONT = re.compile(r"assets/[^/]+/font/[^/]+\.json")


def merge_font(upstream: bytes, ours: bytes, name: str) -> bytes:
    """Our providers added to an upstream font (the effect icons, fishing/effect_icons.py), never over one of its characters."""
    base, extra = json.loads(upstream), json.loads(ours)
    taken = {c for p in base["providers"] for row in p.get("chars", []) for c in row if c != "\u0000"}
    for p in extra["providers"]:
        clash = {c for row in p.get("chars", []) for c in row if c != "\u0000"} & taken
        if clash:
            sys.exit(f"conflict: {name}: upstream already uses {sorted(hex(ord(c)) for c in clash)}")
    base["providers"] += extra["providers"]
    return (json.dumps(base, indent=2) + "\n").encode()


EFFECT_MODELS = REPO / "fishing" / "effect_models.tsv"
# Journal items that aren't their font icon's picture: a vanilla model, tinted (a font picture can't be). ARGB like vanilla's.
EFFECT_MODEL_OVERRIDES = {
    "rad_resistance": {"type": "minecraft:model", "model": "minecraft:item/leather_chestplate",  # a yellow hazmat suit
                       "tints": [{"type": "minecraft:constant", "value": -75715}]},  # 0xFFFED83D, yellow dye
}
DEFAULT_FONT = "assets/minecraft/font/default.json"


def effect_models(pack: dict[str, bytes]) -> dict[str, bytes]:
    """Item models atdisc:effect/<id> for the Alchemist's Journal (our ValhallaMMO fork, C70), one per line of
    fishing/effect_models.tsv (written by `/valhalla journal icons`: model id, icon characters, name). Each shows the
    picture its icon character has in the pack's default font: no new art. A picture in the item or block atlas
    (vanilla textures, our fish sprites) is used where it is; one outside them (the author's font/effect_icons) is copied to
    atdisc:item/effect/, since item models only see those atlases. `pack` holds the pack's files with the fonts merged."""
    if not EFFECT_MODELS.exists():
        return {}
    glyphs: dict[str, str] = {}  # character -> picture file, for providers that draw a single glyph
    for provider in json.loads(pack.get(DEFAULT_FONT, b'{"providers": []}'))["providers"]:
        rows = provider.get("chars", [])
        if provider.get("type") != "bitmap" or not rows or len(rows[0]) != 1:
            continue
        if all(row == "\u0000" for row in rows[1:]):  # one glyph, maybe the first frame of an animated strip
            glyphs.setdefault(rows[0], provider["file"])
    out: dict[str, bytes] = {}
    skipped = []
    for line in EFFECT_MODELS.read_text(encoding="utf8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        model, icon, *_ = (line.split("\t") + ["", ""])[:3]
        chars = [chr(int(c[2:], 16)) for c in icon.split() if c.upper().startswith("U+")]
        file = next((glyphs[c] for c in chars if c in glyphs), None)
        if file is None:
            skipped.append(model)
            continue
        namespace, path = file.removesuffix(".png").split(":", 1) if ":" in file else ("minecraft", file.removesuffix(".png"))
        texture = f"{namespace}:{path}"
        if not path.startswith(("item/", "block/")):
            source = f"assets/{namespace}/textures/{path}.png"
            if source not in pack:
                skipped.append(model)
                continue
            texture = f"atdisc:item/effect/{path.rsplit('/', 1)[-1]}"
            out[f"assets/atdisc/textures/{texture[7:]}.png"] = pack[source]
        out[f"assets/atdisc/models/item/effect/{model}.json"] = (json.dumps(
            {"parent": "minecraft:item/generated", "textures": {"layer0": texture}}, indent=2) + "\n").encode()
        out[f"assets/atdisc/items/effect/{model}.json"] = (json.dumps(
            {"model": {"type": "minecraft:model", "model": f"atdisc:item/effect/{model}"}}, indent=2) + "\n").encode()
    for model, definition in EFFECT_MODEL_OVERRIDES.items():
        out.pop(f"assets/atdisc/models/item/effect/{model}.json", None)
        out[f"assets/atdisc/items/effect/{model}.json"] = (json.dumps({"model": definition}, indent=2) + "\n").encode()
    made = sum(1 for n in out if n.startswith("assets/atdisc/items/"))
    print(f"effect models: {made}" + (f", {len(skipped)} without a picture: {', '.join(skipped)}" if skipped else ""))
    return out


def add_effect_models(pack: dict[str, bytes], into: dict[str, bytes]) -> None:
    for name, data in effect_models(pack).items():
        if name in into and into[name] != data:
            sys.exit(f"conflict: effect model file {name} already exists")
        into[name] = data


def write_zip(out: Path, files_: dict[str, bytes]) -> None:
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files_):
            info = zipfile.ZipInfo(name, FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, files_[name])


def build_local(dist: Path) -> None:
    own = own_files()
    # The author's icon pictures, for the effect models: from the newest release build here, if any
    releases = sorted(dist.glob("ATDiscPack-*.zip"), key=lambda p: p.stat().st_mtime)
    releases = [p for p in releases if p.name != "ATDiscPack-local.zip"]
    upstream = files(releases[-1].read_bytes()) if releases else {}
    view = dict(upstream)
    for name, data in own.items():
        view[name] = merge_font(view[name], data, name) if name in view and FONT.match(name) else data
    add_effect_models(view, own)
    mcmeta = {"pack": dict(PACK_MCMETA["pack"], description="ATDisc: own assets (local test)")}
    own["pack.mcmeta"] = (json.dumps(mcmeta, indent=2) + "\n").encode()
    out = dist / "ATDiscPack-local.zip"
    write_zip(out, own)
    print(f"{out.name}: {len(own)} files, sha1 {hashlib.sha1(out.read_bytes()).hexdigest()}")


def main() -> None:
    version = sys.argv[1] if len(sys.argv) > 1 else sys.exit("usage: python build.py <version> | --local")
    dist = Path(__file__).parent / "dist"
    dist.mkdir(exist_ok=True)
    if version == "--local":
        build_local(dist)
        return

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
    for name, data in own_files().items():
        if name in merged and FONT.match(name):
            merged[name] = merge_font(merged[name], data, name)
            continue
        if name in merged:
            sys.exit(f"conflict: our {name} would replace an upstream file")
        merged[name] = data
    add_effect_models(merged, merged)
    merged["pack.mcmeta"] = (json.dumps(PACK_MCMETA, indent=2) + "\n").encode()

    out = dist / f"ATDiscPack-{version}.zip"
    write_zip(out, merged)

    geyser = files(fetch("valhalla_geyser"))
    for name in ("ValhallaMMObedrock.mcpack", "ValhallaMMOmappings.json"):
        (dist / name).write_bytes(geyser[name])

    sha1 = hashlib.sha1(out.read_bytes()).hexdigest()
    print(f"{out.name}: {len(merged)} files, sha1 {sha1}")


if __name__ == "__main__":
    main()
