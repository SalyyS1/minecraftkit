# Custom Content Deploy: Nexo, CraftEngine and ItemsAdder

`mc_pack_deploy_custom_content` turns a vanilla resource pack folder plus a small item spec into plugin-native configs for **Nexo** and **CraftEngine** (and **ItemsAdder** when requested), then deploys them to a server folder (local or SFTP) with a diff preview, a backup set, atomic writes, rollback, and an optional RCON reload.

Code: `scripts/custom_content_generator.py` (spec validation and config generation), `scripts/custom_content_deployer.py` (plan, apply, rollback, reload). Tests: `tests/test_custom_content_deploy.py`.

`platforms` defaults to `["nexo", "craftengine"]`; add `"itemsadder"` to emit ItemsAdder configs. This page and the generator only cover keys that were checked against the plugins' own documentation (retrieved 2026-12-03: Nexo docs for Nexo 1.29, the CraftEngine wiki `main` branch, and the ItemsAdder wiki).

## Inputs

**Resource pack folder** (`pack_dir`): a vanilla pack with `assets/<namespace>/textures/...` and/or `assets/<namespace>/models/...`, for example the output of an Aseprite export pipeline. `pack.mcmeta` is optional. The kit's Aseprite export writes a compatible layout:
- Items go to `textures/item/<name>.png`, plus `models/item/<name>.json` and, for 1.21.4+, `items/<name>.json`. Reference them with `"texture": "<ns>:item/<name>"` or `"model": "<ns>:item/<name>"`.
- Block textures go to `textures/block/<name>.png` with no model file. Reference them with `"texture": "<ns>:block/<name>"`.
- Animated textures come with `.png.mcmeta` sidecar files, which are copied along with the pack.

**Item spec** (`spec`):

```json
{
  "pack": {"name": "salyvn_gear", "namespace": "salyvn", "author": "SalyVn", "version": "1.0"},
  "items": [
    {"id": "ruby", "display_name": "<red>Ruby", "texture": "salyvn:item/ruby", "lore": ["<!i><gray>Shiny"]},
    {"id": "ruby_sword", "material": "golden_sword", "model": "salyvn:item/ruby_sword"},
    {"id": "ruby_block", "kind": "block", "texture": "salyvn:block/ruby_block", "hardness": 4.5},
    {"id": "chair", "kind": "furniture", "model": "salyvn:item/chair", "seat": [0, 0.5, 0]},
    {"id": "statue", "kind": "furniture", "modelengine_model": "statue"}
  ]
}
```

| Field | Meaning |
|---|---|
| `pack.name` | Folder name: Nexo `items/<name>/` and `pack/external_packs/<name>/`, CraftEngine `resources/<name>/`. |
| `pack.namespace` | Custom namespace (lowercase `a-z0-9_.-`, not `minecraft`). CraftEngine item ids become `<namespace>:<id>`. |
| `kind` | `item` (default), `block` (note-block based), or `furniture`. |
| `texture` / `model` | `namespace:path` without extension. The file must exist in the pack, or generation fails. Use one, not both. |
| `material` | Bukkit material, default `paper`. Emitted upper-case for Nexo, lower-case for CraftEngine. |
| `hardness` | Block only. CraftEngine `block.settings.hardness`; not emitted for Nexo. |
| `hitbox` | Furniture only: `solid` (default) or `none`. |
| `seat` | Furniture only, CraftEngine only: seat offset `[x, y, z]`. |
| `modelengine_model` | Furniture only, CraftEngine only: renders a ModelEngine model as the furniture element. |

## What gets generated

### Nexo

| File | Source |
|---|---|
| `plugins/Nexo/items/<name>/<name>.yml` | Vendors guide: subfolders inside `Nexo/items` |
| `plugins/Nexo/pack/external_packs/<name>/...` (copy of the pack) | Vendors guide and ResourcePack page: external packs are merged into the generated pack |

Keys emitted per item: `itemname`, `material`, `lore`, `Pack.texture` or `Pack.model` (Items page, FAQ "How do I reference a ResourcePack file"). Blocks: `Pack.parent_model: block/cube_all` + `Pack.texture`, and `Mechanics.custom_block: {type: NOTEBLOCK, model: <item id>}` (NoteBlock Mechanic page; `custom_variation` is left for Nexo to assign, as documented). Furniture: `Mechanics.furniture.hitbox.barriers: ["0,0,0"]` for a solid hitbox (Furniture Mechanic page).

Not emitted for Nexo, because the generator does not map them: block hardness, seats, prebuilt block models, and ModelEngine-only furniture. The tool raises an error or adds a warning instead of guessing.

### CraftEngine

| File | Source |
|---|---|
| `plugins/CraftEngine/resources/<name>/pack.yml` (`author`, `version`, `description`, `namespace`) | Project Structure page; bundled `default_assets/pack.yml` |
| `plugins/CraftEngine/resources/<name>/configuration/<name>.yml` | Project Structure: every `.yml` under `configuration/` is loaded |
| `plugins/CraftEngine/resources/<name>/resourcepack/assets/...` | Project Structure: `resourcepack/` mirrors a vanilla pack |

Keys emitted: `items.<ns:id>.material`, `data.item_name`, `data.lore`, `texture` or `model` (Your First Item, Item Models). Blocks use `behavior: {type: block_item, block: {state: {auto_state: note_block, texture|model}, settings: {hardness}, loot: {template: default:loot_table/self}}}`, and the item `model` points at the generated block model (Your First Block). Furniture uses `behavior: {type: furniture_item, rules.ground, furniture.variants.ground.elements/hitboxes, furniture.loot}` (Your First Furniture), with a `{type: model_engine, model: <name>}` element when `modelengine_model` is set (Furniture Variants). CraftEngine documents that textures load only from `textures/item/` and `textures/block/`, so the tool warns about any other texture folder.

### ItemsAdder

| File | Source |
|---|---|
| `plugins/ItemsAdder/contents/<namespace>/configs/<name>.yml` | Contents Folder page, "folders structure method 2" |
| `plugins/ItemsAdder/contents/<namespace>/resourcepack/assets/...` | Same page |

Keys emitted: `info.namespace`, `items.<id>.name` and `lore` (Item Properties > Basic; `name` replaced `display_name` after ItemsAdder 4.0.8), `material`, and `graphics.texture` or `graphics.model` (1.21.4+ Modern Items Creation, which requires ItemsAdder 4.0.13+ and 1.21.4+ clients). Blocks use `behaviours.block.placed_model.type: REAL_NOTE` plus optional `behaviours.block.hardness` (Blocks page). Furniture uses `behaviours.furniture.solid` with the default 1x1x1 hitbox (Furniture Example page). Graphics paths are namespace-relative, so a texture or model from another namespace is rejected. Seats and ModelEngine-only furniture are not emitted. The furniture example page uses the older `resource` key; using `graphics` for furniture follows the Modern Items page, which says `graphics` replaces `resource`. That pairing has not been tested on a live server.

## Actions

| Action | Writes? | Result |
|---|---|---|
| `generate` | No | File list with SHA-256 hashes, plus the full text of every generated `.yml`. |
| `plan` | No | Per-file status: `new`, `changed`, `unchanged`, with unified diffs for text files. On SFTP, `plan` does not connect, and every file is reported as `remote_unchecked`. |
| `apply` | Yes | Writes a backup set to `<root>/.mckit-backups/<backup_id>/` (outside the plugin folders), then writes each new or changed file atomically (temp file and rename). Returns `backup_id`. |
| `rollback` | Yes | Restores replaced files and deletes created files from one `backup_id`. Files changed since that deploy are skipped and reported in `skipped`. |

Targets:

- `local`: `server_root` is the server folder that contains `plugins/`.
- `sftp`: uses `hosting_bridge.open_sftp_session`, the same paramiko connection and auth rules as `mc_sftp_operations`. Credentials come from `sftp.host/username/password/private_key_path` or from an `mc_ops_profile_vault` profile (`sftp.profile`). `sftp.remote_root` is the server folder, and every path is checked against it. Secrets are redacted from errors.

## Reload

Pass `reload: {enabled: true, rcon_host, rcon_port, rcon_password, dry_run}` with `apply` or `rollback`. The tool sends the documented reload commands through the kit's RCON client:

- Nexo: `nexo reload` reloads items, recipes, and the pack (Commands page).
- CraftEngine: `ce reload all` reloads config, recipes, and hosting, then runs `reload_pack` workflows (Commands reference; Project Structure says texture and model changes need `all`).
- ItemsAdder: `iazip` runs `/iareload` and generates the pack (Commands page).

`reload.dry_run` defaults to `true`. Neither plugin's documentation says whether these commands accept console or RCON senders. That support is assumed here and has not been verified.

## Example

```json
{"name": "mc_pack_deploy_custom_content", "arguments": {
  "action": "plan",
  "spec": {"pack": {"name": "salyvn_gear", "namespace": "salyvn"}, "items": [{"id": "ruby", "texture": "salyvn:item/ruby"}]},
  "pack_dir": "D:/packs/salyvn_gear",
  "platforms": ["nexo", "craftengine"],
  "target": "local",
  "server_root": "D:/servers/staging"
}}
```

Review the plan, run it again with `"action": "apply"`, and keep the returned `backup_id` so you can roll back.

The same flow is available from the command line. The CLI takes a local folder or an SFTP vault profile; it never accepts a password on the command line:

```bash
python scripts/custom_content_deployer.py plan --spec spec.json --pack-dir packs/salyvn_gear --platform nexo --platform craftengine --server-root servers/staging
python scripts/custom_content_deployer.py apply --spec spec.json --pack-dir packs/salyvn_gear --sftp-profile prod --remote-root /home/container
python scripts/custom_content_deployer.py rollback --server-root servers/staging --backup-id 20261203T010203Z-1a2b3c4d
```

## Sources

- Nexo: <https://docs.nexomc.com/community-guides/vendors>, <https://docs.nexomc.com/configuration/items>, <https://docs.nexomc.com/general-usage/faq>, <https://docs.nexomc.com/mechanics/custom-block-mechanics/noteblock-mechanic>, <https://docs.nexomc.com/mechanics/furniture-mechanic>, <https://docs.nexomc.com/configuration/resourcepack>, <https://docs.nexomc.com/general-usage/commands>
- CraftEngine wiki source (<https://github.com/Xiao-MoMi/craft-engine-wiki>): `docs/getting_start/project_structure.mdx`, `items.mdx`, `item_models.mdx`, `first_block.mdx`, `first_furniture.mdx`, `docs/configuration/furniture/variants.mdx`; commands: <https://xiao-momi.github.io/craft-engine-wiki/reference/commands>
- ItemsAdder: <https://wiki.itemsadder.com/plugin-usage/beginners/configs-and-resourcepack>, <https://wiki.itemsadder.com/adding-content/items/item-properties/basic>, <https://wiki.itemsadder.com/adding-content/items/modern-items-creation>, <https://wiki.itemsadder.com/adding-content/blocks>, <https://wiki.itemsadder.com/adding-content/furnitures/example>, <https://wiki.itemsadder.com/plugin-usage/plugin-configuration/commands>
- CraftEngine source (<https://github.com/Xiao-MoMi/craft-engine>): `common-files/src/main/resources/resources/default_assets/pack.yml`, `default_templates/configuration/templates/loot_tables.yml` (defines `default:loot_table/self` and `default:loot_table/furniture`), `commands.yml`
