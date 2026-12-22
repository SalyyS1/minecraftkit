---
name: mc-client
description: "Decide what one Minecraft player sees: cutscenes and first-join camera flights over the spawn, floating text and holograms that show each player something else, fake blocks and houses that differ per player, display entities, particles, weather, what phone (Bedrock, Geyser) players see, or an installed Fabric or NeoForge client mod. Vietnamese: phim cắt cảnh, camera bay quanh spawn, chữ lơ lửng, mỗi người thấy khác nhau. Use for client-side, per-player view, fake block, fake entity, hologram, projection, camera, cinematic and Polymer requests."
---

# Minecraft Client And Projection

`KIT` = `../minecraftkit` after install, `../..` in the source repository; `references/`, `scripts/`, `data/` and `docs/` below are inside it.
You run every command yourself. The user hears results in plain words, in their language, and sees pictures.

Decide first: must it work on an unmodified client, or may players install a mod? Say which one you build.

## Workflow

1. Record the server platform and version, the client types (Java, Bedrock, modded) and who may see the effect.
2. Read `references/client-and-projection.md`. Add `references/packets-and-protocols.md` or `references/nms-and-mappings.md` only if its decision table sends you there, and `references/mod-development.md` for a client mod.
   A cutscene or camera flight: `references/cutscenes.md` with `scripts/cutscene_kit.py`; it needs no plugin.
3. Use the Paper API before packets. Keep the collision of every fake block equal to the real one.
4. List how the client can lose your view (chunk resend, teleport, click, world change, quit, plugin stop) and handle each case.
5. Put a limit per tick on snapshots, block changes and particles. Keep the decision logic free of server classes and test it.
6. Check with a real client, including "off": the view must be the same as before.

Working example in the source repository: `showcase/client` (SeasonLens).

## Limits

Gameplay facts come from the server, never from the projection. No hidden clients, session or token access, anti-cheat bypass, remote code loading, or screens that imitate a login.
