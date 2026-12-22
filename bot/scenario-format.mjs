/** Scenario files: defaults, validation with readable messages, {placeholders}. No network, no dependencies. */
import { SHAPES, shapePoints, minSpacing } from "./shapes.mjs";

export const MAX_BOTS = 40;
const LOOPBACK = /^(localhost|127(\.\d{1,3}){3}|::1)$/i;
const FACES = ["south", "north", "east", "west", "centre", "out"];

/** Every step type, its required fields and what it does. The README table is generated from the same words. */
export const STEPS = {
  walk: { needs: ["to"], help: "walk to [x, z]; spread = gap between bots, via = list of way points" },
  form: { needs: ["shape", "center"], help: `make a shape (${SHAPES.join(", ")}); around = [x, z, radius] of an obstacle to walk around` },
  goto_each: { needs: ["points"], help: "bot number i walks to points[i]" },
  chat: { needs: ["say"], help: "one bot after another says a line; say = text or list of texts" },
  command: { needs: ["run"], help: "every selected bot types a /command" },
  emote: { needs: ["kind"], help: "wave, bow, jump or ripple" },
  look: { needs: ["at"], help: "look at [x, y, z]" },
  wait: { needs: ["ms"], help: "do nothing" },
  console: { needs: ["run"], help: "server console commands over RCON; each = true repeats them per bot; expect = regex on the replies" },
  open: { needs: ["block"], help: "open the container at [x, y, z] and take = item name out of it" },
  rejoin: { needs: [], help: "leave and join again, cycles times" },
  expect: { needs: ["what"], help: "check: online, chat, no_chat, inventory, position, health" },
};
const EMOTES = ["wave", "bow", "jump", "ripple"];
const EXPECTS = ["online", "chat", "no_chat", "inventory", "position", "health"];

export function isLoopback(host) {
  return LOOPBACK.test(String(host));
}

/** Fill in defaults and return { scenario, problems, warnings }. Problems are sentences that name the place to fix. */
export function normalise(raw, overrides = {}) {
  const problems = [];
  const warnings = [];
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return { scenario: null, problems: ["The scenario must be a JSON object."], warnings };
  const server = { host: "127.0.0.1", port: 25565, version: "1.21.11", ...raw.server, ...drop(overrides.server) };
  const cast = { ...raw.cast };
  if (overrides.bots) cast.count = overrides.bots;
  const count = Number(cast.count ?? cast.names?.length ?? 1);
  if (!Number.isInteger(count) || count < 1 || count > MAX_BOTS) problems.push(`cast.count must be a whole number from 1 to ${MAX_BOTS}, got ${cast.count}.`);
  const prefix = cast.prefix || "Bot";
  const names = Array.from({ length: Math.max(0, Math.min(count, MAX_BOTS)) || 0 }, (_, i) => cast.names?.[i] ?? `${prefix}${String(i + 1).padStart(2, "0")}`);
  for (const name of names) if (!/^\w{3,16}$/.test(name)) problems.push(`Player name "${name}" is not valid: use 3 to 16 letters, digits or _.`);
  if (new Set(names.map((n) => n.toLowerCase())).size !== names.length) problems.push("Two bots have the same name; the server would kick the first one.");
  const port = Number(server.port);
  if (!Number.isInteger(port) || port < 1 || port > 65535) problems.push(`server.port must be 1 to 65535, got ${server.port}.`);

  const check = (list, label) => {
    if (list !== undefined && !Array.isArray(list)) { problems.push(`${label} must be a list of steps.`); return []; }
    return (list || []).map((step, i) => {
      const where = `${label}[${i + 1}]${step?.name ? ` "${step.name}"` : ""}`;
      const spec = STEPS[step?.do];
      if (!spec) { problems.push(`${where}: unknown "do": ${JSON.stringify(step?.do)}. Use one of ${Object.keys(STEPS).join(", ")}.`); return step; }
      for (const key of spec.needs) if (step[key] === undefined) problems.push(`${where}: "${step.do}" needs "${key}".`);
      if (step.do === "emote" && !EMOTES.includes(step.kind)) problems.push(`${where}: kind must be ${EMOTES.join(", ")}.`);
      if (step.do === "expect" && !EXPECTS.includes(step.what)) problems.push(`${where}: what must be ${EXPECTS.join(", ")}.`);
      if (step.face !== undefined && !Array.isArray(step.face) && !FACES.includes(step.face)) problems.push(`${where}: face must be ${FACES.join(", ")} or [x, z].`);
      if (step.around !== undefined && !(Array.isArray(step.around) && step.around.length === 3 && step.around.every(Number.isFinite))) problems.push(`${where}: around must be [x, z, radius].`);
      for (const key of ["pattern", "expect", "item"]) {
        if (typeof step[key] === "string") try { new RegExp(step[key], "i"); } catch (e) { problems.push(`${where}: ${key} is not a valid regular expression (${e.message}).`); }
      }
      const who = pick(step.who, names);
      if (!who.length) problems.push(`${where}: "who" selects no bot.`);
      if (step.do === "form" && step.center !== undefined && who.length) {
        try {
          const gap = minSpacing(shapePoints({ ...step, count: who.length }));
          if (gap < 0.75) warnings.push(`${where}: bots stand only ${gap} blocks apart; use a larger "size" or fewer bots.`);
        } catch (e) { problems.push(`${where}: ${e.message}`); }
      }
      return { ...step, name: step.name || `${step.do}${step.shape ? ` ${step.shape}` : ""}` };
    });
  };
  const steps = check(raw.steps, "steps");
  if (!steps.length && !problems.length) problems.push('The scenario has no "steps".');
  const scenario = {
    name: raw.name || "Bot scenario", description: raw.description || "", server: { ...server, port }, names,
    vars: { ...raw.vars, ...drop(overrides.vars) },
    join: { stagger_ms: 300, timeout_ms: 30000, view_distance: 2, ...raw.join },
    setup: check(raw.setup, "setup"), steps, teardown: check(raw.teardown, "teardown"),
  };
  scenario.needsConsole = [...scenario.setup, ...steps, ...scenario.teardown].some((s) => s?.do === "console" && !s.optional);
  return { scenario, problems, warnings };
}

const drop = (o = {}) => Object.fromEntries(Object.entries(o || {}).filter(([, v]) => v !== undefined));

/** who: "all" (default), a number, a name, a list of those, or { from, to } (1-based, inclusive). */
export function pick(who, names) {
  const all = names.map((_, i) => i);
  if (who === undefined || who === "all") return all;
  if (Array.isArray(who)) return [...new Set(who.flatMap((w) => pick(w, names)))];
  if (typeof who === "number") return all.filter((i) => i === who - 1);
  if (typeof who === "string") return all.filter((i) => names[i] === who);
  if (typeof who === "object" && who) return all.filter((i) => i + 1 >= (who.from ?? 1) && i + 1 <= (who.to ?? names.length));
  return [];
}

/** Replace {name}, {i}, {x} ... ; unknown placeholders stay as they are so SNBT like {id:"x"} survives. */
export function fill(text, values) {
  return String(text).replace(/\{([a-z_]\w*)\}/gi, (all, key) => (key in values ? String(values[key]) : all));
}

/** Yaw in degrees (0 = south, 90 = west, as in F3) for a face setting. */
export function faceYaw(face, at, center) {
  if (face === undefined) return null;
  const toward = (x, z) => (Math.atan2(-(x - at[0]), z - at[1]) * 180) / Math.PI;
  if (Array.isArray(face)) return toward(face[0], face[1]);
  if (face === "centre") return toward(center[0], center[1]);
  if (face === "out") return toward(2 * at[0] - center[0], 2 * at[1] - center[1]);
  return { south: 0, west: 90, north: 180, east: -90 }[face];
}
