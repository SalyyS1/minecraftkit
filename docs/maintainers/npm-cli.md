# MCKit npm CLI

## Overview

The `minecraftkit` npm package provides a short command surface for installing and diagnosing **MCKit**. It is deliberately small and dependency-free: the package contains a byte-synchronized copy of the reviewed PowerShell bootstrap, while the bootstrap remains responsible for GitHub-release SHA-256 verification, bounded archive extraction and transactional installation.

## Public usage

```powershell
npx minecraftkit install --target both

npm install minecraftkit
npx minecraftkit doctor

npm install -g minecraftkit
minecraftkit doctor
minecraftkit commands
minecraftkit update claude
```

`install` and `update` accept `codex`, `claude`, or `both`; `both` is the default. Use `--dry-run` to validate the selected release and print the transactional plan without changing global skills. Use `--version x.y.z` only when deliberately pinning a GitHub Kit release.

## Commands

| Command | Purpose |
|---|---|
| `install` | Runs the local bundled bootstrap for the selected target. |
| `update` | Alias for `install`; resolves the latest verified GitHub release. |
| `doctor` | Reports Node, PowerShell, Python and Codex/Claude installation topology. |
| `commands` | Lists the `mc:*` routes. |
| `mcp` | Starts the MCP server; every tool is reachable through `mc_find_tool`, `mc_run_tool` and `mc_run_change`. For experts, `--tools core\|all\|<group>,...` changes which tools are listed directly. |
| `docs` | Prints the VI/EN docs URL (`wiki` still works as an alias). |
| `version` | Prints the npm CLI package version. |

## Package maintenance

Run from `npm/`:

```powershell
npm run check
npm run pack:dry-run
```

`npm run check:bootstrap` fails if the bundled bootstrap diverges from `scripts/install-from-github.ps1`. The release tarball contains only CLI code, the bootstrap, README, notice and package metadata; it never contains the large research corpus, credentials, a postinstall hook or telemetry.

## Published package

[`minecraftkit`](https://www.npmjs.com/package/minecraftkit) on npm. The licence is the one of the repository; see `LICENSE` and [NOTICE.md](../../NOTICE.md).
