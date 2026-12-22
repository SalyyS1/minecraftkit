# Codex And Claude Compatibility

MCKit by **SalyVn / Salyyy** installs one canonical knowledge root plus one thin route skill per domain for both clients. Claude also receives path-based `/mc:*` command wrappers.

## Compatibility Matrix

| Concern | Codex | Claude | Shared implementation |
|---|---|---|---|
| canonical root | `$HOME/.agents/skills/minecraftkit` | `$HOME/.claude/skills/minecraftkit` | validated physical copy |
| focused routes | `$HOME/.agents/skills/mc-*` | `$HOME/.claude/skills/mc-*` | sibling `SKILL.md` wrappers |
| slash commands | auto-routing skill descriptions | `$HOME/.claude/commands/mc.md` and `mc/*.md` | `/mc`, `/mc:build`, `/mc:core`, `/mc:rpg`, etc. |
| discovery metadata | `name`, `description` | `name`, `description` | only common frontmatter keys |
| progressive disclosure | metadata, wrapper, shared references/data | same | wrappers locate sibling `minecraftkit` |
| client UI metadata | optional `agents/openai.yaml` | ignored safely | does not change workflow |
| path resolution | sibling core or source root | sibling core or source root | scripts use `__file__` or explicit root |

The legacy `$HOME/.../minecraft-rpg-kit` targets are preserved during v2 installation; they are not silently replaced or deleted.

## Canonical Payload

The project repository is the source of truth. Global targets are independent physical copies, never junctions/symlinks. The core includes guides, catalogs, references and scripts. Tests, the website, showcases, the npm package and `docs/maintainers/` stay in the repository; route wrappers remain small enough for automatic discovery without loading the complete knowledge base.

## Install Transaction

`scripts/install-global.ps1`:

1. Validates source paths, the domain catalog and all source trees.
2. Builds only the selected target plan: the core and the route skills, and for Claude also the commands.
3. Stages every payload beside its final target.
4. Validates both staged canonical cores and compares SHA-256 tree manifests for every payload.
5. Moves existing targets to `~/.minecraftkit/backups/<date>-<version>/`, outside every skills and commands folder, so that no client finds a second copy.
6. Promotes all staged targets and rechecks physical trees/hashes.
7. Rolls back promoted targets in reverse order and restores backups on any failure.
8. After success, moves the `*.backup-<date>-<id>` folders of earlier installers to `~/.minecraftkit/backups/earlier-installers/` and removes all but the three newest backups of the current scheme.

Earlier backups are never deleted, and neither is a backup that holds a `/mc` command the user wrote. Of `~/.minecraftkit` the installers use only `backups/`; everything else in it belongs to the user. To go back to an older version, move the folders from a backup to where they were.

It rejects overlapping roots, path escapes, unsafe names and reparse points. It never modifies `.system`, hooks, rules, MCP settings or unrelated client configuration.

Preview without writes:

```text
powershell -ExecutionPolicy Bypass -File scripts/install-global.ps1 -Target both -PlanOnly
```

## Install From GitHub

Run one PowerShell command for the intended client. The bootstrap verifies the release ZIP against its published SHA-256 sidecar before safe extraction and transactional installation.

```powershell
# Codex only
& ([scriptblock]::Create((Invoke-RestMethod 'https://raw.githubusercontent.com/SalyyS1/minecraftkit/main/scripts/install-from-github.ps1'))) -Target codex

# Claude only
& ([scriptblock]::Create((Invoke-RestMethod 'https://raw.githubusercontent.com/SalyyS1/minecraftkit/main/scripts/install-from-github.ps1'))) -Target claude

# Both
& ([scriptblock]::Create((Invoke-RestMethod 'https://raw.githubusercontent.com/SalyyS1/minecraftkit/main/scripts/install-from-github.ps1'))) -Target both
```

## Validation And Discovery Smoke Tests

Run the complete release validator from a source checkout or extracted release package, before installation:

```text
python scripts/validate_kit.py .
```

The installer validates that full staged source first, then intentionally omits the nested `skill-wrappers` directory from each installed canonical root so agents discover exactly one canonical skill plus its sibling routes. After installation, smoke-test each canonical root with:

```text
python scripts/query_sources.py shader --domain shader --limit 1
python scripts/query_api.py ActiveModel --plugin ModelEngine --limit 1
```

Also verify `.version` in the installed `manifest.json`, one canonical `SKILL.md`, the sibling `mc-*` skills, and, for Claude, `commands/mc.md` and `commands/mc/*.md`. Do not run the full source-layout validator against the intentionally filtered canonical install.

Positive triggers should activate the narrow route: “ship this Kotlin Paper plugin” -> `mc:build`; “debug this Iris shader” -> `mc:shader`; “design MMOItems stats” -> `mc:rpg`; “migrate this ProtocolLib packet” -> `mc:protocol`. A generic non-Minecraft task should not invoke the kit.

Claude commands accept the task in `$ARGUMENTS`, activate the matching skill and preserve the same evidence/safety contract. Codex relies on the rich skill descriptions for auto-routing.

## Drift Detection

The release manifest hashes the authoritative catalogs. Installation compares complete filtered payload manifests in memory. A changed global file is drift; edit the canonical repository and reinstall instead.
