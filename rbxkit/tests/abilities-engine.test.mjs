// Abilities, carrying and blows with two players in the test engine: real physics, real messages, two devices. Without r-engine it is skipped.
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { findEngine, runJobs } from "../scripts/lib/play/engine.mjs";

const HERE = dirname(fileURLToPath(import.meta.url)), CORE = process.env.RBXKIT_TEST_CORE ?? join(HERE, "..", "core"), SCENE = join(HERE, "abilities-engine"), SECONDS = 36;

test("the second player sees the sign before the blow, forged wishes change nothing, a carried tower is never lost", async (t) => {
  const folder = mkdtempSync(join(tmpdir(), "rbxkit abilities ")), slashes = (...path) => resolve(...path).replaceAll("\\", "/");
  t.after(() => rmSync(folder, { recursive: true, force: true, maxRetries: 10 }));
  mkdirSync(join(folder, "src"));
  writeFileSync(join(folder, "rbxkit.json"), '{ "name": "abilities" }');
  writeFileSync(join(folder, "default.project.json"), JSON.stringify({ name: "abilities", emitLegacyScripts: false, tree: { $className: "DataModel",
    Workspace: { $properties: { StreamingEnabled: false, SignalBehavior: "Deferred", PlayerCharacterDestroyBehavior: "Enabled", FallenPartsDestroyHeight: -500 } }, Players: { $properties: { RespawnTime: 2 } },
    ReplicatedStorage: { $path: slashes(CORE, "ReplicatedStorage"), Want: { $path: slashes(HERE, "fx-engine", "Want.luau") }, Cards: { $path: slashes(SCENE, "Cards.luau") } },
    ServerScriptService: { $path: slashes(CORE, "ServerScriptService"), Yard: { $path: slashes(SCENE, "Yard.server.luau") } } } }));
  const ctx = makeContext({ folder, quiet: true }), engine = findEngine(ctx);
  if (!engine) return t.skip("r-engine is not here");
  const job = { id: "two", seconds: SECONDS, args: ["--rojo", ctx.project.path("default.project.json"), "--mount", `StarterPlayer/StarterPlayerScripts/RunTest=${join(SCENE, "Play.client.luau")}`, "--run-context", "loopback", "--physics", "on", "--fps", "60", "--seconds", String(SECONDS), "--offline", "--max-wall-seconds", "70",
    "--client-profile", JSON.stringify([{ identity: { name: "Mia", userId: 4001 } }, { identity: { name: "Leo", userId: 4002 } }])] };
  const [result] = await runJobs(ctx, engine, [job], { limit: 85 });
  if (result.late) return t.skip("the computer was too slow for this run");
  const lines = result.lines.map((line) => line.text), bad = lines.filter((line) => line.startsWith("BAD "));
  for (const line of lines.filter((one) => one.startsWith("FACT "))) t.diagnostic(line.slice(5));
  assert.deepEqual([...bad, ...result.errors.map((row) => `${row.text} ${row.trace ?? ""}`), ...(result.broken ? [result.broken] : [])], []);
  for (const line of lines.filter((one) => one.startsWith("END "))) t.diagnostic(line);
  assert.equal(lines.filter((line) => line.startsWith("END ")).length, 2, `both players have to reach the end: ${lines.slice(-4).join(" | ")}`);
  return undefined;
});
