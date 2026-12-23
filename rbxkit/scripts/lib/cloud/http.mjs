// Talks to Open Cloud, the official door of Roblox for programs. Standard library only.
//   const cloud = openCloud(ctx, key)
//   await cloud.get("/cloud/v2/universes/1", { right: "universe:read" })
//   await cloud.send("PATCH", "/assets/v1/assets/2", { form: { request: {…}, fileContent: { data, type, name } }, right: "universe:publish" })
// It waits when Roblox says "too many requests", tries again after short faults, and turns every error into a sentence and a next step.
// The key travels only in the header x-api-key and only to apis.roblox.com (in tests: to this computer).
// Errors and waiting: https://create.roblox.com/docs/cloud/reference/errors and /rate-limits, read 23 December 2026.
import { setTimeout as sleep } from "node:timers/promises";
import { FORM, hide } from "./key.mjs";

export const HOME = "https://apis.roblox.com";

function base(ctx) {
  const other = process.env.RBXKIT_CLOUD_BASE;
  if (!other) return HOME;
  // Only for our tests. A key must never be sent to a foreign address because of a variable.
  if (!["127.0.0.1", "localhost", "[::1]"].includes(new URL(other).hostname)) ctx.fail("RBXKIT_CLOUD_BASE may only name this computer.", "Remove the variable.");
  return other.replace(/\/$/, "");
}

// The answers of Roblox have several shapes: { errors: [{ message }] }, { code, message }, { error, message }, { title, errors: { field: [...] } }.
export function reasonOf(text) {
  let body;
  try { body = JSON.parse(text); } catch { return text.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim().slice(0, 300); }
  const list = [];
  if (Array.isArray(body.errors)) list.push(...body.errors.map((one) => one.message ?? one.detail ?? JSON.stringify(one)));
  else if (body.errors && typeof body.errors === "object") list.push(...Object.entries(body.errors).map(([field, words]) => `${field}: ${[].concat(words).join(" ")}`));
  if (typeof body.error === "object" && body.error?.message) list.push(body.error.message);
  for (const field of ["message", "detail", "title"]) if (typeof body[field] === "string" && !list.includes(body[field])) list.push(body[field]);
  return list.filter(Boolean).join("; ").slice(0, 400);
}

// How long to wait: the time the answer names, else longer and longer. In seconds.
export function pauseOf(headers, attempt) {
  const after = headers.get("retry-after");
  if (after) {
    const seconds = Number(after);
    if (Number.isFinite(seconds)) return Math.max(0.2, seconds);
    const day = Date.parse(after);
    if (!Number.isNaN(day)) return Math.max(0.2, (day - Date.now()) / 1000);
  }
  const reset = Number.parseFloat(headers.get("x-ratelimit-reset") ?? "");
  return Number.isFinite(reset) && reset > 0 ? reset : 2 ** attempt;
}

export function openCloud(ctx, { key, from }, { patience = Number(process.env.RBXKIT_CLOUD_PATIENCE || 240), timeout = 120_000 } = {}) {
  const root = base(ctx);
  const cloud = { calls: 0, waited: 0, get, send, poll, about };

  // What Roblox knows about this key: name, rights, on or off, expired. Changes nothing. The one call that carries the key in its
  // body, as the page "Manage API keys" (part "Introspect API keys") describes it.
  async function about() {
    let answer;
    try { answer = await fetch(`${root}/api-keys/v1/introspect`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ apiKey: key }), signal: AbortSignal.timeout(30_000), redirect: "error" }); }
    catch (error) { return { error: hide(error.cause?.code ?? error.message, key) }; }
    const text = await answer.text();
    if (!answer.ok) return { wrong: answer.status < 500, status: answer.status, reason: hide(reasonOf(text), key) };
    try { return JSON.parse(text); } catch { return { error: "no readable answer" }; }
  }

  async function get(path, options = {}) { return send("GET", path, options); }

  // options: json | form | raw + type, right (what the key must allow), what (words for "not found"), safe (may be sent twice), empty (404 gives null)
  async function send(method, path, options = {}) {
    const { json, form, raw, type, right = "", what = "this", safe = method === "GET", empty = false } = options;
    const give = (said, advice, extra = {}) => { const { status, code, reason } = extra; try { ctx.fail(said, advice); } catch (error) { throw Object.assign(error, { status, fault: code, reason, cloud: true }); } }; // error.code stays the exit code of the command
    for (let attempt = 0; ; attempt++) {
      const headers = { "x-api-key": key, accept: "application/json", "user-agent": `rbxkit/${ctx.kit.version}` };
      let body;
      if (json !== undefined) (headers["content-type"] = "application/json"), (body = JSON.stringify(json));
      else if (raw !== undefined) (headers["content-type"] = type), (body = raw);
      else if (form) {
        body = new FormData();
        for (const [name, value] of Object.entries(form)) {
          if (value?.data !== undefined) body.append(name, new Blob([value.data], { type: value.type }), value.name);
          else body.append(name, typeof value === "string" ? value : JSON.stringify(value));
        }
      }
      cloud.calls++;
      let answer, text;
      try {
        answer = await fetch(root + path, { method, headers, body, signal: AbortSignal.timeout(timeout), redirect: "error" });
        text = await answer.text();
      } catch (error) {
        const code = error.cause?.code ?? (error.name === "TypeError" ? error.cause?.message ?? "no connection" : error.name);
        if (safe && attempt < 3) { await wait(2 ** attempt * Number(process.env.RBXKIT_CLOUD_STEP || 1)); continue; }
        if (code === "TimeoutError" || code === "UND_ERR_HEADERS_TIMEOUT") give("Roblox did not answer in time.", safe ? "Try again in some minutes." : "The order may have arrived all the same. Look first (rbx cloud versions, rbx assets), then try again.", { code });
        if (["ENOTFOUND", "EAI_AGAIN", "ENETUNREACH", "EHOSTUNREACH"].includes(code)) give("There is no connection to Roblox (apis.roblox.com).", "Check the internet connection of this computer. In a closed room of an assistant (sandbox) the network may be switched off: ask the person to allow it.", { code });
        give(`The connection to Roblox broke (${hide(code ?? error.message, key)}).`, safe ? "Try again in some minutes." : "The order may have arrived all the same. Look first, then try again.", { code });
      }
      if (answer.ok) {
        if (!text) return {};
        try { return JSON.parse(text); } catch { return { text }; }
      }
      const status = answer.status, reason = hide(reasonOf(text), key), tail = reason ? ` Roblox says: ${reason}` : "";
      if (status === 429) {
        const seconds = pauseOf(answer.headers, attempt);
        if (cloud.waited + seconds > patience) give("Roblox asks for fewer requests, and the pause is longer than the kit waits.", `Try again in ${Math.ceil(seconds / 60)} minute(s). The limits count for all keys of one person together.`, { status, reason });
        if (seconds > 3) ctx.say(`Roblox asks for a pause of ${Math.ceil(seconds)} seconds. The kit waits.`);
        await wait(seconds, true);
        continue;
      }
      if ([500, 502, 503, 504].includes(status)) {
        // After a fault nobody knows whether an order was carried out. Only questions, and orders that do no harm twice, are repeated.
        if ((safe || status === 503) && attempt < 4) { await wait(pauseOf(answer.headers, attempt)); continue; }
        give(`Roblox itself has a fault right now (${status}).${tail}`, safe ? "Try again later. https://status.roblox.com shows known faults." : "The order may have been carried out all the same. Look first (rbx cloud versions, rbx assets), then try again.", { status, reason });
      }
      if (status === 404 && empty) return null;
      if (status === 401) give(`Roblox does not accept the key from ${from}: it is wrong, switched off or expired.${tail}`, `Look at its state on ${FORM}. A key that is not used for 60 days expires by itself. How to make a new one: rbx cloud key`, { status, reason });
      if (status === 403) give(`The key may not do this here.${right ? ` It needs the right ${right}` + (options.game ? ` for the game ${options.game}.` : ".") : ""}${tail}`, `Open the key on ${FORM}, add ${right || "the missing right"} and choose the game there. Or the account itself may not do it: a group role without the right, or an account with a warning.`, { status, reason });
      if (status === 404) give(`Roblox does not find ${what}.${tail}`, "Compare the numbers: rbx cloud shows which game is remembered, rbx cloud game NUMBER changes it.", { status, reason });
      if (status === 409) give(`Roblox refuses because something else holds ${what}.${tail}`, "Usual causes: the place belongs to another game, or it is open in Studio with Team Create. Close it there and try again.", { status, reason });
      if (status === 413) give("The file is too large for Roblox.", "A place may be 100 MB, a picture, sound or model 20 MB.", { status, reason });
      give(`Roblox refuses the request (${status}).${tail}`, options.advice ?? "The interface may have changed since this kit was made. Report the sentence above to the makers of RBXKit.", { status, reason });
    }
  }

  async function wait(seconds, counted = false) {
    if (counted) cloud.waited += seconds;
    await sleep(seconds * 1000);
  }

  // Asks again and again until ready(answer) is true. Longer pauses each time, at most 8 seconds.
  async function poll(path, ready, { limit = 180, first = 1, ...options } = {}) {
    const step = Number(process.env.RBXKIT_CLOUD_STEP || first), start = Date.now();
    for (let pause = step; ; pause = Math.min(pause * 1.5, 8)) {
      const answer = await send("GET", path, options);
      if (ready(answer)) return answer;
      if (Date.now() - start > limit * 1000) return Object.assign(answer, { late: true });
      await wait(pause);
    }
  }
  return cloud;
}
