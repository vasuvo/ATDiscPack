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
