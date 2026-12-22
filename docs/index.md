# MCKit documents

Start with the smallest document that answers the question. The guides that the skills use are in
[`references/`](../references/); the pages here go deeper.

| Need | Document |
|---|---|
| Build and ship a Kotlin or Java plugin | [Plugin engineering handbook](plugin-engineering-handbook.md) |
| Choose a public Minecraft platform or plugin API | [Minecraft ecosystem API atlas](minecraft-ecosystem-api-atlas.md) |
| Understand how the ten indexed RPG plugins work | [Plugin architecture and logic](plugin-architecture-and-logic.md) |
| Reuse proven engineering patterns | [Professional engineering patterns](professional-engineering-patterns.md) |
| See which plugin offers which RPG feature | [RPG feature catalog](rpg-feature-catalog.md) |
| Design a new addon | [Original addon blueprints](original-addon-blueprints.md) |
| Draw in Aseprite and export to a pack | [Aseprite resource pack pipeline](aseprite-resource-pack-pipeline.md) |
| Deploy to Nexo, CraftEngine or ItemsAdder | [Custom content deploy](custom-content-deploy.md) |
| Connect to a hosting panel or a VPS | [Hosting, 2FA and SFTP](HOSTING_2FA_SFTP_GUIDE.md) |
| Plan memory for test bots | [Memory use of test bots](BOT_OPTIMIZATION_BENCHMARKS.md) |

Look up symbols with the tools instead of opening the index files:

```text
python scripts/query_api.py <terms>                    # classes and methods of the indexed plugins
python scripts/query_sources.py <terms> --domain <id>  # reviewed GitHub repositories
```

How the data was collected, and how the kit is built and installed, is described in
[`docs/maintainers/`](https://github.com/SalyyS1/minecraftkit/tree/main/docs/maintainers) of the repository.

## Confidence labels

- `VERIFIED_UPSTREAM`: the pinned original project, source or document shows it.
- `VERIFIED_BYTECODE`: read directly from the class files of the plugin.
- `DERIVED_SOURCE`: behaviour concluded from decompiled source, with the path.
- `ORIGINAL_DESIGN`: a new idea of this kit.
- `UNVERIFIED`: depends on the version or the running server and needs a test.

The kit contains no Minecraft or plugin jar, no class file and no decompiled method body.
