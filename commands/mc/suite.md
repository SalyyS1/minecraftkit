---
description: Run the companion SalyyS1 command-line tools (packmerge, packmigrate, shadersmith, glyphsmith, pluginscope, foliascan, serverdoctor) as one checked pipeline through mc:suite.
argument-hint: "[suite tool discovery, multi-tool audit, or resource pack + plugin toolchain pipeline]"
---

# /mc:suite

Activate the installed `mc-suite` skill for the `/mc:suite` route:

<request>$ARGUMENTS</request>

See which tools are installed with `mc_suite_catalog`, take the commands from `references/unified-salyvn-toolchain.md`, and run them with `mc_suite_orchestrate`. mcstage has to be built from source, and `texlab` and `rp-engine` cannot be downloaded today: say so instead of guessing commands for them.
