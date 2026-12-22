---
name: mc-qa
description: "Test a Minecraft plugin or server build end to end and give a pass or fail verdict: is this plugin ready for a live server, static jar checks, a disposable Paper server, bot scenario, tick times (TPS/MSPT), main-thread stalls, listener and task leaks, log errors, and a self-contained HTML report. Vietnamese: plugin này chạy ổn không, test giùm plugin trước khi mở sv. Use whenever someone asks to QA, verify, smoke-test or release-check a plugin, to measure whether one given plugin lags or leaks, or to add such a check to CI. A whole server that lags starts with minecraftkit."
---

# Plugin QA On A Real Server

`KIT` = `../minecraftkit` after install, `../..` in the source repository; `references/`, `scripts/`, `data/` and `docs/` below are inside it.
You run every command yourself. The user hears results in plain words, in their language, and sees pictures.

A verdict needs evidence from a running server. Never report a pass for something that was only planned or simulated.

## Workflow

1. Load `KIT/references/end-to-end-qa-pipeline.md`. It has the check list, thresholds, the reasons behind them and the pitfalls.
2. Get the jar, its dependencies, the exact Paper version and a sentence on what the plugin must do. Ask the user to accept the Minecraft EULA for the test server.
3. Use `showcase/qa/qa.py` from the repository or the `season-qa.zip` download. The installed skill folder does not contain it.
4. Write a scenario that uses the plugin's real features, with a server-side check for each. The default scenario only proves that the plugin loads and survives joins.
5. Run it, open the HTML report, and quote the failing checks with method and line.
6. Fix the cause and run the same command again. Do not raise a limit or drop a step to get a pass.

## Safety

Test on a throw-away server bound to 127.0.0.1, never on the live one. Run only jars the user trusts: a plugin has the rights of the user who starts the server. Send log questions without a test run to the serverdoctor steps in `mc-suite`, and hosting questions to `mc-ops`.
