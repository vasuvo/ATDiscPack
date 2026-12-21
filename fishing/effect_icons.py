"""Writes assets/minecraft/font/default.json: the icons of ATDisc's own ValhallaMMO effects.

The characters come from our ValhallaMMO fork (`FishEffectIcons.java`, U+E900 up); each is drawn from a vanilla texture or a
fish's sprite (no new art). build.py adds these providers to the author's default font instead of replacing it.

    python -I fishing/effect_icons.py [path to FishEffectIcons.java]
"""
import json
import re
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
JAVA = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO.parent.parent / "plugins" / "ValhallaMMO" / "core" / "src" / "main" / "java" \
    / "me" / "athlaeos" / "valhallammo" / "potioneffects" / "FishEffectIcons.java"
OUT = REPO / "assets" / "minecraft" / "font" / "default.json"

# effect -> texture. "fish:<id>" is a fish's sprite in this pack; anything else is a vanilla texture.
TEXTURES = {
    "CONSTRICT": "fish:chasm_eel",
    "SUNDER": "fish:obsidian_sword_fish",
    "RAD_CURE": "minecraft:item/milk_bucket",
    "RAD_RESISTANCE": "minecraft:item/golden_chestplate",  # the journal's item is yellow leather (build.py EFFECT_MODEL_OVERRIDES)
    "IRRADIATE": "fish:radgill",
    "RAGE": "fish:marstilus",
    "GRUDGE": "fish:vengeance",
    "FRENZY": "fish:shadow_shark",
    "NETTLES": "fish:luminescent_jellyfish",
    "BLOODSCENT": "minecraft:item/redstone",
    "BREACH": "fish:arapaima",
    "UPSTREAM": "minecraft:item/salmon",
    "LAVA_DRAGON": "minecraft:item/lava_bucket",
    "PLUNGE": "minecraft:item/pointed_dripstone",
    "OVERGROWTH": "minecraft:item/bone_meal",
    "SHIMMER": "fish:rainbow_jelly",
    "REEF": "minecraft:block/tube_coral",
    "NEPTUNES_FAVOUR": "minecraft:item/trident",
    "SUGAR_RUSH": "minecraft:item/sugar",
    "SCORCH": "minecraft:item/fire_charge",
    "MAUL": "fish:great_white_shark",
    "SKEWER": "fish:swordfish",
    "DEVOUR": "minecraft:item/bone",
    "SIPHON": "fish:soulsucker",
    "SNATCH": "minecraft:item/lead",
    "BULL_RUSH": "fish:bull_shark",
    "DRAGON_CLOUD": "minecraft:item/dragon_breath",
    # the fish added on 2026-12-19 (ValhallaMMO C74)
    "MAGPIE": "fish:jewelback",
    "RALLY": "fish:the_old_mayor",
    "STATIC": "fish:thunderfin",
    "FALLOUT": "fish:radiant_guppy",
    "STORM": "fish:charged_thunderfin",
    "PHOTOSYNTHESIS": "fish:solarfish",
    "LAZING": "fish:pandafish",
    "WITCH": "fish:witchfish",
    "FROST_WALKER": "fish:ice_cod",
    "SEWER_GUT": "fish:sewer_catfish",
    "PETAL_CLOUD": "fish:flowerfish",
    "MUTATION": "fish:deformed_carp",
    "PLAGUE": "fish:ratfish",
    "HEX": "minecraft:item/fermented_spider_eye",
    "MIRAGE": "fish:mirage_catfish",
    "GILDED_SCALES": "minecraft:item/gold_nugget",
    "PRISM": "minecraft:item/amethyst_shard",
    "STARFALL": "fish:cosmic_cod",
    "PUFFER_BLAST": "minecraft:item/pufferfish",
}


def icons() -> dict[str, str]:
    text = JAVA.read_text(encoding="utf8")
    found = {m[0]: chr(int(m[1], 16)) for m in re.findall(r"put\(\"([A-Z_]+)\", '\\u([0-9A-Fa-f]{4})'\)", text)}
    if not found:
        sys.exit(f"no icons found in {JAVA}")
    return found


def png_size(path: Path) -> tuple[int, int]:
    return struct.unpack(">II", path.read_bytes()[16:24])


def provider(texture: str, char: str) -> dict:
    rows = 1
    if texture.startswith("fish:"):
        png = REPO / "assets" / "atdisc" / "textures" / "item" / "fish" / f"{texture[5:]}.png"
        if not png.exists():
            sys.exit(f"no sprite {png}")
        w, h = png_size(png)
        rows = h // w if h > w and h % w == 0 else 1  # an animated strip: the first frame only
        texture = f"atdisc:item/fish/{texture[5:]}"
    # like the author's icons: 8 pixels high, standing on the line
    return {"type": "bitmap", "file": f"{texture}.png", "ascent": 8, "height": 8, "chars": [char] + ["\u0000"] * (rows - 1)}


def main() -> None:
    found = icons()
    missing = sorted(set(found) - set(TEXTURES))
    unused = sorted(set(TEXTURES) - set(found))
    if missing or unused:
        sys.exit(f"effects without a texture: {missing}; textures for no effect: {unused}")
    providers = [provider(TEXTURES[effect], char) for effect, char in found.items()]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"providers": providers}, indent=2) + "\n", encoding="utf8")
    print(f"{OUT.relative_to(REPO).as_posix()}: {len(providers)} effect icons")


if __name__ == "__main__":
    main()
