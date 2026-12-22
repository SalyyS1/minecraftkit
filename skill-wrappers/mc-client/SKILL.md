---
name: mc-client
description: "Build what one Minecraft player sees: per-player fake blocks, holograms, display entities, particles, weather and camera from the server, or an installed Fabric/NeoForge client mod. Use for client-side, per-player view, fake block, fake entity, hologram, projection, camera, Polymer, or Geyser/Bedrock display requests."
---

# Minecraft Client And Projection

Decide first: must it work on an unmodified client, or may players install a mod? Say which one you build.

## Workflow

1. Record the server platform and version, the client types (Java, Bedrock, modded) and who may see the effect.
2. Find the shared `minecraftkit` root: `../minecraftkit` next to this skill after installation, or `../..` in the source repository.
3. Read `references/client-and-projection.md`. Add `references/packets-and-protocols.md` or `references/nms-and-mappings.md` only if its decision table sends you there, and `references/mod-development.md` for a client mod.
4. Use the Paper API before packets. Keep the collision of every fake block equal to the real one.
5. List how the client can lose your view (chunk resend, teleport, click, world change, quit, plugin stop) and handle each case.
6. Put a limit per tick on snapshots, block changes and particles. Keep the decision logic free of server classes and test it.
7. Check with a real client, including "off": the view must be the same as before.

Working example in the source repository: `showcase/client` (SeasonLens).

## Limits

Gameplay facts come from the server, never from the projection. No hidden clients, session or token access, anti-cheat bypass, remote code loading, or screens that imitate a login.
