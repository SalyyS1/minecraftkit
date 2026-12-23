# MCKit

Teaches Claude Code and Codex to make Minecraft maps, packs, shaders, dialogs, models and plugins, and to test them in the game. By **SalyVn / Salyyy**. [Website](https://salyys1.github.io/minecraftkit/) · [Examples](https://salyys1.github.io/minecraftkit/showcase.html) · [Tiếng Việt](https://salyys1.github.io/minecraftkit/vi/)

## Install

```bash
npx minecraftkit
```

It finds your assistant, installs the kit and gets what your computer is missing. Then say what you want, for example: "Use MCKit and make me a jungle temple spawn for my Minecraft server. Show me pictures first." [How it works](https://salyys1.github.io/minecraftkit/start.html)

To install without questions:

```bash
npx minecraftkit install --target both     # or claude, or codex
```

## Commands

Your assistant runs these for you.

```text
minecraftkit new | build | look | check | try | undo | ship     # one project; every command has --help
minecraftkit install [codex|claude|both] [--dry-run] [--version x.y.z]
minecraftkit update [codex|claude|both]
minecraftkit mcp [--print-config] [--root <dir>]
minecraftkit doctor [--json]
minecraftkit commands [--json]
minecraftkit docs
minecraftkit version
```

`install` defaults to `both`. `--dry-run` downloads and validates the selected release but asks the transactional installer to make no global writes. `mcp` launches the zero-dependency Python JSON-RPC 2.0 MCP server over stdio (or prints `mcpServers` configuration JSON when `--print-config` is passed). `doctor` checks Node, PowerShell (or the built-in Node POSIX fallback on Linux/macOS), Python, and current Codex/Claude install topology.

## Security model

The CLI executes its locally packaged bootstrap (`lib/install-from-github.ps1` when PowerShell is available, or `lib/posix-installer.js` on Linux/macOS without `pwsh`); it never evaluates a raw remote script. Both paths download the selected GitHub release ZIP plus its `.sha256` checksum, verify SHA-256 in constant time, reject unsafe archives (path traversal, symlinks, case collisions, CRC mismatches), and run the audited transactional physical-copy installer. No telemetry, postinstall hook, or background update check exists.

See the [VI/EN docs](https://salyys1.github.io/minecraftkit/start.html), the [repository](https://github.com/SalyyS1/minecraftkit), and `NOTICE.md` for provenance and redistribution limits.
