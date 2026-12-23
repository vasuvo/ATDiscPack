"""Writes the fishing overhaul's assets into assets/atdisc/ (item model definitions, models, textures) and CREDITS-FISHING.md.

    python -I fishing/sync_art.py [path to the ATDisc workspace's server/ folder]

Sources, all local (nothing is downloaded):
- server/fishing-build/fish-ids.tsv: every catalogue fish and its item model (atdisc:fish/<id>);
- server/fishing-catalogue.md and its build.py: which sprite each fish uses (Tide 2 by default, or the "Art" column);
- server/fishing-catalogue/tide/textures and art/<source>/: the sprites, as build.py cached them;
- server/fishing-catalogue/art/journals/: Tide's cooked fish and fishing journal (cooked_demo.py's cache), which
  cooked_art.py turns into the dish textures (from each fish's sprite) and the two journals;
- ValhallaMMO's atdisc/fishing_content.yml (next to the workspace's server/ folder): the dishes and their names.

A rod, bait or crate whose sprite isn't in the cache gets a placeholder that points at a vanilla model, so the item still
shows something sensible. Fetch the Tide sprite into the cache (see TIDE_GEAR) and rerun to replace it. No art is made here.
"""
import csv
import importlib.util
import re
import json
import shutil
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SERVER = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO.parent.parent / "server"
CAT = SERVER / "fishing-catalogue"
TIDE_TEX = CAT / "tide" / "textures"
ART = CAT / "art"
NS = REPO / "assets" / "atdisc"
CONTENT = SERVER.parent / "plugins" / "ValhallaMMO" / "core" / "src" / "main" / "resources" / "atdisc" / "fishing_content.yml"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cooked_art  # noqa: E402

SOURCES = {  # key -> (name, author, licence, link)
    "tide": ("Tide 2", "Lightning64", "used with the author's permission (granted to ATDisc, 2026)",
             "https://github.com/Lightning-64/Tide-2"),
    "lf": ("Lava Fishing", "TeamSunset", "AGPL-3.0", "https://github.com/teamsunset/LavaFishing"),
    "ndu": ("Nether Depths Upgrade", "Scouter456 (textures by Crydigo)", "MIT",
            "https://github.com/Scouter456/Nether_Depths_Upgrade"),
    "am": ("Alex's Mobs", "AlexModGuy", "GPL-3.0 / LGPL-3.0", "https://github.com/AlexModGuy/AlexsMobs"),
    "ac": ("Alex's Caves", "AlexModGuy and Noonyeyz", "GPL-3.0 / LGPL-3.0", "https://github.com/AlexModGuy/AlexsCaves"),
    "xf": ("x_farming", "SaKeL", "CC-BY-SA-4.0", "https://bitbucket.org/minetest_gamers/x_farming"),
    "af": ("Advanced Fishing", "NightKosh", "LGPL-3.0", "https://github.com/NightKosh/Advanced-Fishing"),
    "f101": ("Fishing 101", "Macck209", "MIT", "https://github.com/Macck209/Fishing101"),
    "rats": ("Rats", "AlexModGuy", "LGPL-3.0", "https://github.com/AlexModGuy/Rats"),
}

# Gear: item model id (under atdisc:) -> (Tide sprite name or None, vanilla placeholder model, cast placeholder for rods)
RODS = {"crystal": "crystal", "prismarine": "prismarine", "suncatcher": "sunflower", "breeze": "breeze",
        "blazing": "blazing", "echo": "echo", "midas": "midas"}
BAITS = {  # bait id -> (Tide sprite, vanilla placeholder)
    "worms": ("bait", "minecraft:item/string"),
    "live_bait": (None, "minecraft:item/tropical_fish"),
    "pearl_lure": (None, "minecraft:item/heart_of_the_sea"),
    "incandescent_bait": ("incandescent_bait", "minecraft:item/glowstone_dust"),
    "bottom_bait": (None, "minecraft:item/slime_ball"),
    "chum": (None, "minecraft:item/rotten_flesh"),
    "spinner": (None, "minecraft:item/tripwire_hook"),
    "krill": ("shiny_bait", "minecraft:item/glow_berries"),  # Tide's Shiny Bait: a bucket of glowing green
    "glitter_lure": ("magnetic_bait", "minecraft:item/gold_nugget"),  # Tide's Magnetic Bait: a magnet
    "soul_bait": ("abyss_bait", "minecraft:item/ink_sac"),  # Tide's Abyss Bait: a purple jar
    "ember_bait": ("lucky_bait", "minecraft:item/blaze_powder"),  # Tide's Lucky Bait: a bucket of embers
    "stardust": (None, "minecraft:item/glowstone_dust"),
    "fly_lure": (None, "minecraft:item/feather"),
    "dough_ball": (None, "minecraft:item/bread"),
}
DROPS = {  # sea-creature drops (fishing-overhaul.md 1d); no sprites exist yet
    "tangled_line": "minecraft:item/string",
    "bog_resin": "minecraft:item/resin_clump",
    "brine_pearl": "minecraft:item/ender_pearl",
    "barnacle_plate": "minecraft:item/turtle_scute",
    "rime_scale": "minecraft:item/armadillo_scute",
    "lure_bulb": "minecraft:item/glow_berries",
    "void_thread": "minecraft:item/string",
    "captains_compass": "minecraft:item/nautilus_shell",
    "matriarchs_crown": "minecraft:item/golden_helmet",
}
CRATE_THEMES = ["freshwater", "swamp", "sea", "frozen", "cave", "lava", "fire_kingdom", "abyss", "end", "sky"]  # all HauntedCrates themes
CRATE_TIERS = ["wooden", "iron", "gold", "relic"]
# Tide sprites the catalogue cache doesn't have yet. With the author's permission they can be fetched into
# server/fishing-catalogue/tide/textures/ (Tide repo path src/main/resources/assets/tide/textures/item/<name>.png).
TIDE_GEAR = sorted({f"{t}_fishing_rod" for t in RODS.values()} | {f"{t}_fishing_rod_cast" for t in RODS.values()}
                   | {b for b, _ in BAITS.values() if b})


def load_build():
    spec = importlib.util.spec_from_file_location("catalogue_build", CAT / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def png_ok(p):
    return p.exists() and p.stat().st_size > 0


def png_size(p):
    return struct.unpack(">II", p.read_bytes()[16:24])


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")


def model_ref(model):
    return {"type": "minecraft:model", "model": model}


def add_texture(src_png, rel, used, source):
    """Copy a sprite (and its animation .mcmeta) to textures/item/<rel>.png; returns the texture id."""
    dest = NS / "textures" / "item" / f"{rel}.png"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src_png, dest)
    meta = src_png.with_name(src_png.name + ".mcmeta")
    if png_ok(meta):
        shutil.copyfile(meta, dest.with_name(dest.name + ".mcmeta"))
    else:
        w, h = png_size(src_png)
        if w != h:
            print(f"  note: {rel} is {w}x{h} with no animation file")
    used.append((rel, source, src_png.name))
    return f"atdisc:item/{rel}"


def simple_item(rel, texture, parent="minecraft:item/generated"):
    write_json(NS / "models" / "item" / f"{rel}.json", {"parent": parent, "textures": {"layer0": texture}})
    write_json(NS / "items" / f"{rel}.json", {"model": model_ref(f"atdisc:item/{rel}")})


def main():
    build = load_build()
    if NS.exists():
        shutil.rmtree(NS)
    rows = list(csv.DictReader((SERVER / "fishing-build" / "fish-ids.tsv").open(encoding="utf8"), delimiter="\t"))
    # catalogue art per fish id: (source, texture name) list, as build.py maps it
    art = {}
    for zone in build.parse():
        for f in zone["fish"]:
            fid = build.fish_id(f.get("Fish", ""))
            if fid:
                art[fid] = [tuple(a.split(":", 1)) for a in build.arts(f)]
    used, missing, placeholders = [], [], []

    def sprite(fid, suffix=""):
        """(png path, source) for a fish sprite, or None."""
        if art.get(fid):
            src, tex = art[fid][0]
            p = ART / src / f"{tex}{suffix}.png"
            return (p, src) if png_ok(p) else None
        tid = build.IDS.get(fid.replace("_", " "), fid)
        tid = {"angler_fish": "anglerfish", "flying_dutchmans_sock": "dutchman_sock"}.get(fid, tid)
        p = TIDE_TEX / f"{tid}{suffix}.png"
        return (p, "tide") if png_ok(p) else None

    fish_count = 0
    for r in rows:
        if not r["item_model"]:
            continue  # vanilla fish keep their own look
        fid = r["item_model"].split("/", 1)[1]
        # A renamed fish keeps its id (Phantaray is still endray): its art is under the catalogue's new name
        by_name = build.fish_id(r["name"])
        if not art.get(fid) and art.get(by_name):
            art[fid] = art[by_name]
        s = sprite(fid)
        if not s:
            missing.append(fid)
            continue
        simple_item(f"fish/{fid}", add_texture(s[0], f"fish/{fid}", used, s[1]))
        fish_count += 1
        shiny = sprite(fid, "_shiny")
        if shiny and not art.get(fid):
            simple_item(f"fish/{fid}_shiny", add_texture(shiny[0], f"fish/{fid}_shiny", used, "tide"))
    # Sweetish Fish comes in five colours: the main model is red, the others are ready for later.
    for colour in ("yellow", "green", "blue", "pink"):
        p = ART / "ac" / f"sweetish_fish_{colour}.png"
        if png_ok(p):
            simple_item(f"fish/sweetish_fish_{colour}", add_texture(p, f"fish/sweetish_fish_{colour}", used, "ac"))

    # Dishes (ValhallaMMO gives a dish the item model atdisc:dish/<fish id>): the fish's sprite cooked by a rule picked
    # from the dish's name, and the journals (atdisc:journal/angler, EvenMoreFish; atdisc:journal/alchemist, ValhallaMMO).
    # Recoloured from hand-made textures by cooked_art.py's per-pixel rules; credited to the textures they come from.
    fish_source = {rel: src for rel, src, _ in used}
    dish_count = 0
    dishes = yaml_dishes()
    for key, name in dishes.items():
        src = NS / "textures" / "item" / "fish" / f"{key}.png"
        if f"fish/{key}" not in fish_source or not png_ok(ART / "journals" / "tide_cooked_fish.png"):
            missing.append(f"dish/{key}")
            continue
        im, rule, tide_shape = cooked_art.cooked(src, name, ART / "journals")
        dest = NS / "textures" / "item" / "dish" / f"{key}.png"
        dest.parent.mkdir(parents=True, exist_ok=True)
        im.save(dest)
        simple_item(f"dish/{key}", f"atdisc:item/dish/{key}")
        used.append((f"dish/{key}", fish_source[f"fish/{key}"], f"{key}.png, {rule}"))
        if tide_shape:
            used.append((f"dish/{key}", "tide", f"cooked_fish_slice/large_cooked_fish, {rule}"))
        dish_count += 1
    for jid, (hue, emblem) in cooked_art.JOURNAL_COVERS.items():
        if not png_ok(ART / "journals" / "tide_fishing_journal.png"):
            missing.append(f"journal/{jid}")
            continue
        dest = NS / "textures" / "item" / "journal" / f"{jid}.png"
        dest.parent.mkdir(parents=True, exist_ok=True)
        cooked_art.journal(ART / "journals", hue, emblem).save(dest)
        simple_item(f"journal/{jid}", f"atdisc:item/journal/{jid}")
        used.append((f"journal/{jid}", "tide", "fishing_journal.png, recoloured"))

    # Rods: the cast state swaps the model, as vanilla's fishing rod does.
    rod_items = {f"rod/{k}": t for k, t in RODS.items()}
    rod_items["echo_fishing_rod"] = "echo"  # the Echo Rod's id as the EvenMoreFish fork looks for it
    for item_id, tide_name in rod_items.items():
        idle, cast = TIDE_TEX / f"{tide_name}_fishing_rod.png", TIDE_TEX / f"{tide_name}_fishing_rod_cast.png"
        if png_ok(idle) and png_ok(cast):
            name = item_id.split("/")[-1]
            for state, p in (("", idle), ("_cast", cast)):
                tex = add_texture(p, f"rod/{name}{state}", used, "tide")
                write_json(NS / "models" / "item" / "rod" / f"{name}{state}.json",
                           {"parent": "minecraft:item/handheld_rod", "textures": {"layer0": tex}})
            on_false, on_true = f"atdisc:item/rod/{name}", f"atdisc:item/rod/{name}_cast"
        else:
            on_false, on_true = "minecraft:item/fishing_rod", "minecraft:item/fishing_rod_cast"
            placeholders.append(item_id)
        write_json(NS / "items" / f"{item_id}.json", {"model": {
            "type": "minecraft:condition", "property": "minecraft:fishing_rod/cast",
            "on_false": model_ref(on_false), "on_true": model_ref(on_true)}})

    for bid, (tide_name, fallback) in BAITS.items():
        p = TIDE_TEX / f"{tide_name}.png" if tide_name else None
        if p and png_ok(p):
            simple_item(f"bait/{bid}", add_texture(p, f"bait/{bid}", used, "tide"))
        else:
            write_json(NS / "items" / "bait" / f"{bid}.json", {"model": model_ref(fallback)})
            placeholders.append(f"bait/{bid}")

    for theme in CRATE_THEMES:  # haunted crates look like a barrel (fishing-overhaul.md 1c)
        for tier in CRATE_TIERS:
            write_json(NS / "items" / "crate" / f"{theme}_{tier}.json", {"model": model_ref("minecraft:block/barrel")})
    for did, fallback in DROPS.items():  # MythicMobs gives the drops the item model atdisc:material/<id>
        write_json(NS / "items" / "material" / f"{did}.json", {"model": model_ref(fallback)})
        placeholders.append(f"material/{did}")

    # The fish journal's font (EvenMoreFish fork, JournalStyle.FONT): hunger shanks for a dish's food and saturation, drawn
    # with vanilla's own HUD sprites (no new art). U+E000 a full shank, U+E001 a half.
    write_json(NS / "font" / "journal.json", {"providers": [
        {"type": "bitmap", "file": "minecraft:gui/sprites/hud/food_full.png", "ascent": 7, "height": 9, "chars": ["\ue000"]},
        {"type": "bitmap", "file": "minecraft:gui/sprites/hud/food_half.png", "ascent": 7, "height": 9, "chars": ["\ue001"]},
    ]})

    write_credits(used)
    print(f"{fish_count} fish models (+ {sum(1 for u in used if u[0].endswith('_shiny'))} shiny), "
          f"{dish_count} dishes, {len(cooked_art.JOURNAL_COVERS)} journals, {len(rod_items)} rods, {len(BAITS)} baits, {len(CRATE_THEMES) * len(CRATE_TIERS)} crates, {len(DROPS)} drops")
    print("No sprite (no model written):", ", ".join(missing) or "none")
    print("Placeholders (vanilla model):", ", ".join(placeholders) or "none")


def yaml_dishes():
    """fish id -> dish name, from fishing_content.yml's dishes section (read by hand: no yaml module needed)."""
    out, inside = {}, False
    for line in CONTENT.read_text(encoding="utf8").splitlines():
        if line.startswith("dishes:"):
            inside = True
        elif inside and line and not line.startswith(" "):
            break
        elif inside:
            m = re.match(r'  ([a-z0-9_]+): \{name: "([^"]+)"', line)
            if m:
                out[m.group(1)] = m.group(2)
    return out


def write_credits(used):
    by_src = {}
    for rel, src, name in used:
        by_src.setdefault(src, []).append((rel, name))
    lines = ["# Fishing art credits", "",
             "Generated by `fishing/sync_art.py`. The `atdisc` namespace's textures are hand-made pixel art by the authors below,",
             "unchanged, except `textures/item/dish/` and `textures/item/journal/`: those are recoloured from the listed",
             "textures by simple per-pixel rules in `fishing/cooked_art.py` (a cooked colour ramp from Tide's cooked fish, a hue",
             "shift; Tide's cooked-fish shapes for steaks, sashimi and feasts). ATDisc is a small, non-commercial private server.",
             "Each licence's full text belongs next to this file before the pack is published.", ""]
    for src, items in sorted(by_src.items(), key=lambda kv: list(SOURCES).index(kv[0])):
        name, author, lic, link = SOURCES[src]
        lines += [f"## {name}, by {author}", "", f"- Source: {link}", f"- Licence: {lic}",
                  f"- Files ({len(items)}): " + ", ".join(f"`textures/item/{rel}.png`" for rel, _ in sorted(items)), ""]
    (REPO / "CREDITS-FISHING.md").write_text("\n".join(lines), encoding="utf8")


if __name__ == "__main__":
    main()
