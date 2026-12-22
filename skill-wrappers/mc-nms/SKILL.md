---
name: mc-nms
description: "Use Minecraft server internals safely: NMS, CraftBukkit, Mojang mappings, paperweight-userdev, dev bundles, one module per version, startup checks, fallbacks, and moving internals to 26.x. Use whenever NMS, internals, mapping, Mojmap, Yarn, Parchment, paperweight, reflection, or remap is mentioned."
---

# Minecraft NMS And Mappings

First prove that the public API cannot do it. Search the API jar of the exact version; memory is often years behind.

## Workflow

1. Record every exact Minecraft version to support, the platform build and the Java version.
2. Find the shared `minecraftkit` root: `../minecraftkit` next to this skill after installation, or `../..` in the source repository.
3. Read `references/nms-and-mappings.md`.
4. If the API can do it, use the API and stop.
5. Otherwise build: an interface without server classes, one paperweight module per version, a plugin module that cannot see server classes.
6. Choose the implementation by exact version, load it by name, run a self-test at startup, and fall back with one clear log line.
7. Compile against every dev bundle and start every listed server. Also start one that is not listed.

Working example in the source repository: `showcase/nms` (NmsBridge, 1.21.11 and 26.3).

## Limits

Do not publish Mojang or Paper jars, dev bundles, mappings or decompiled source. Do not promise a version that was not started. Do not hide linkage errors.
