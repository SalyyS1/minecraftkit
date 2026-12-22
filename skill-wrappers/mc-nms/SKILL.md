---
name: mc-nms
description: "Use Minecraft server internals safely, and repair a plugin that breaks after every update with NoSuchMethodError or NoClassDefFoundError in net.minecraft or craftbukkit: NMS, CraftBukkit, Mojang mappings, paperweight-userdev, dev bundles, one module per version, startup checks, fallbacks, and moving internals to 26.x. Use whenever NMS, internals, mapping, Mojmap, Yarn, Parchment, paperweight, reflection, or remap is mentioned."
---

# Minecraft NMS And Mappings

`KIT` = `../minecraftkit` after install, `../..` in the source repository; `references/`, `scripts/`, `data/` and `docs/` below are inside it.
You run every command yourself. The user hears results in plain words, in their language, and sees pictures.

First prove that the public API cannot do it. Search the API jar of the exact version; memory is often years behind.

## Workflow

1. Record every exact Minecraft version to support, the platform build and the Java version.
2. Read `references/nms-and-mappings.md`.
3. If the API can do it, use the API and stop.
4. Otherwise build: an interface without server classes, one paperweight module per version, a plugin module that cannot see server classes.
5. Choose the implementation by exact version, load it by name, run a self-test at startup, and fall back with one clear log line.
6. Compile against every dev bundle and start every listed server. Also start one that is not listed.

Working example in the source repository: `showcase/nms` (NmsBridge, 1.21.11 and 26.3).

## Limits

Do not publish Mojang or Paper jars, dev bundles, mappings or decompiled source. Do not promise a version that was not started. Do not hide linkage errors.
