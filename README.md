# ATDiscPack

Resource packs for the ATDisc Minecraft server (Paper 26.3).

- **Java:** one merged pack, because vane sends its pack with `replace=true` and only one can be active.
  Contents: [vane](https://github.com/oddlama/vane) 1.23.0 official pack + ValhallaMMO's default pack
  ("1.21.4+", from the [ValhallaMMO wiki](https://github.com/Athlaeos/ValhallaMMO/wiki/Default-Resource-Pack-%F0%9F%8E%A8)).
  The two share no asset files. vane distributes it via `ResourcePack.CustomResourcePack` in
  `plugins/vane-core/config.yml` (URL + SHA-1 of the release asset).
- **Bedrock:** ValhallaMMO's community Geyser pack (by Mohammadmt7, from the
  [wiki](https://github.com/Athlaeos/ValhallaMMO/wiki/Geyser-Resource-Pack-%F0%9F%8E%A8)):
  `ValhallaMMObedrock.mcpack` -> `plugins/Geyser-Spigot/packs/`,
  `ValhallaMMOmappings.json` -> `plugins/Geyser-Spigot/custom_mappings/`.

All artwork belongs to its original authors; this repo only re-packages it for one server.

## Build and release

```
python build.py <version>
gh release create v<version> dist/* --repo vasuvo/ATDiscPack
```

`build.py` downloads the upstream packs, checks them against pinned SHA-1s, and prints the merged pack's
SHA-1 for vane's config. When vane updates its pack, bump the pinned URL/SHA-1, rebuild, release a new
version, and update vane's config.

## Own assets: the fishing overhaul (`atdisc` namespace)

`assets/atdisc/` holds the fishing overhaul's items (ATDisc workspace: `server/fishing-overhaul.md`). It is written by
`python -I fishing/sync_art.py`, which reads the catalogue's local sprite cache in the workspace (`server/fishing-catalogue/`)
and `server/fishing-build/fish-ids.tsv`. Edit those and rerun; don't edit `assets/atdisc/` by hand.

| Item model | What |
| :--- | :--- |
| `atdisc:fish/<id>` | Every catalogue fish (EvenMoreFish `item-model`), plus `<id>_shiny` for the 14 shinies |
| `atdisc:rod/<name>`, `atdisc:echo_fishing_rod` | Themed rods (crystal, prismarine, suncatcher, breeze, blazing, echo, midas), with the cast state |
| `atdisc:bait/<id>` | The 11 EvenMoreFish baits |
| `atdisc:crate/<theme>_<tier>` | Haunted crates (barrel look) |
| `atdisc:drop/<id>` | Sea-creature drops |
| `atdisc:dish/<fish id>` | The 38 cooked dishes: the fish's sprite cooked by a rule from the dish's name (`fishing/cooked_art.py`) |
| `atdisc:journal/angler`, `atdisc:journal/alchemist` | The two journal books: Tide's journal in teal (its own blue emblem) and crimson (a cream emblem) |
| `atdisc:effect/<id>` | ValhallaMMO effects' icons, for the Alchemist's Journal (made by `build.py`, see below) |

**Effect icons:** `assets/minecraft/font/default.json` holds the icons of our own ValhallaMMO effects (characters from U+E900,
listed in the fork's `FishEffectIcons.java`), each a vanilla texture or a fish's sprite. `python -I fishing/effect_icons.py`
writes it; it stops if an effect has no picture. `build.py` adds these to the author's default font rather than replacing
it, and stops if a character is already taken there.

**Effect item models** `atdisc:effect/<id>` (the Alchemist's Journal in our ValhallaMMO fork, C70, with
`atdisc_journal_item_models: true`): `build.py` makes one per line of `fishing/effect_models.tsv` from the picture that
effect's icon character has in the default font, the author's (`font/effect_icons`, copied to `atdisc:item/effect/` at
build time, since item models only see the item and block atlases) or ours above. No picture is committed here. The TSV is a
copy of the file `/valhalla journal icons` writes (`plugins/ValhallaMMO/atdisc_effect_icons.tsv`); run it again and copy it
when effects are added. `--local` takes the author's pictures from the newest release build in `dist/`.

Rods, baits and drops are **placeholders** pointing at vanilla models until their sprites are in the cache (the script
lists them). No art is generated: the sprites are hand-made, by the authors in [CREDITS-FISHING.md](CREDITS-FISHING.md),
which ships inside the pack. `python build.py --local` makes `dist/ATDiscPack-local.zip` with only these assets, for
testing without downloading the upstream packs; a release build adds them to the merged pack.
