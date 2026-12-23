// A stand-in for Open Cloud on this computer, so that every command that talks to Roblox can be tested without an account.
// It is strict on purpose: it wants the key in the header, the right for exactly this game, the documented form of each request,
// and it answers in the shapes of the official description (create.roblox.com/docs/cloud/openapi.json, read 23 December 2026).
// It is not Roblox. What passes here has the right form; whether Roblox agrees is only known after a try with a real key.
//   const roblox = await startStandin();  roblox.url  roblox.key  roblox.log  roblox.game(GAME)  roblox.next({ match, status, … })  roblox.close()
import { createServer } from "node:http";
import { createHash } from "node:crypto";

export const GAME = 7000000011, PLACE = 90000000022; // the numbers of the one game that exists in the beginning
export const KEY = "test-key-for-the-stand-in-0123456789abcdef";
const ALL = ["universe:read", "universe:write", "universe:publish", "universe-places:write", "universe.place:read", "universe.place:write", "universe.place.luau-execution-session:read", "universe.place.luau-execution-session:write", "asset:read", "asset:write", "universe.analytics:read", "creator-store-product:read", "legacy-asset:manage", "universe.content-quality:read", "developer-product:read", "game-pass:read"];

function parts(body, type) {
  const mark = /boundary=(?:"([^"]+)"|([^;]+))/.exec(type)?.slice(1).find(Boolean), list = {};
  if (!mark) return null;
  let at = body.indexOf(`--${mark}`);
  while (at >= 0) {
    const from = at + mark.length + 4, end = body.indexOf(`--${mark}`, from);
    if (end < 0) break;
    const cut = body.indexOf("\r\n\r\n", from), head = body.subarray(from, cut).toString("utf8");
    list[/name="([^"]+)"/.exec(head)?.[1]] = { type: /content-type: *([^\r\n]+)/i.exec(head)?.[1] ?? "", file: /filename="([^"]*)"/.exec(head)?.[1], data: body.subarray(cut + 4, end - 2) };
    at = end;
  }
  return list;
}

export async function startStandin(settings = {}) {
  const state = {
    keys: { [KEY]: { name: "RBXKit", rights: new Set(settings.rights ?? ALL), games: settings.games ?? "*", owner: 77, enabled: true, expired: false } },
    games: {}, operations: {}, tasks: {}, assets: {}, log: [], faults: [], nextAsset: 9000001, nextOperation: 1, polls: settings.polls ?? 1, review: settings.review ?? 1, numbers: {}, bands: {}, store: [], files: {},
  };
  const makeGame = (universe, place, more = {}) => (state.games[universe] = { universe, name: "My Game", description: "", visibility: "PRIVATE", owner: "user", root: place, desktopEnabled: true, mobileEnabled: true, tabletEnabled: true, consoleEnabled: false, vrEnabled: false, ageRating: "AGE_RATING_UNSPECIFIED", ...more, places: { [place]: { name: more.name ?? "My Game", description: more.description ?? "", serverSize: 12, versions: [{ number: 1, published: true, at: "2026-12-20T08:00:00Z", data: Buffer.from("<roblox!first") }], previews: [], icon: "", team: false } } });
  makeGame(GAME, PLACE);
  const placeOf = (id) => { for (const game of Object.values(state.games)) if (game.places[id]) return { game, place: game.places[id] }; return null; };

  const server = createServer(async (request, response) => {
    const chunks = [];
    for await (const chunk of request) chunks.push(chunk);
    const body = Buffer.concat(chunks), url = new URL(request.url, "http://x"), path = url.pathname, method = request.method;
    const entry = { method, path: path + url.search, type: request.headers["content-type"] ?? "", key: request.headers["x-api-key"], bytes: body.length };
    state.log.push(entry);
    const send = (code, value, headers = {}) => { entry.code = code; if (entry.cutAfter) { for (const one of Object.values(state.operations)) one.answer ??= one.make?.(); return request.socket.destroy(); } const data = Buffer.isBuffer(value) ? value : Buffer.from(JSON.stringify(value)); response.writeHead(code, { "content-type": "application/json", "content-length": data.length, ...headers }); response.end(data); };
    // Files of the store come from another host without a key. A key sent there would be a leak.
    if (path.startsWith("/cdn/")) return entry.key ? send(400, { message: "the key was sent to a file server" }) : send(200, state.files[path.slice(5)] ?? Buffer.alloc(0), { "content-type": "application/octet-stream" });
    if (path !== "/api-keys/v1/introspect" && body.includes(KEY)) return send(400, { message: "the key stands in the body" });
    if (entry.path.includes(KEY)) return send(400, { message: "the key stands in the address" });
    const fault = state.faults.find((one) => one.times !== 0 && (!one.match || one.match.test(`${method} ${entry.path}`)));
    if (fault) { if (fault.times > 0) fault.times--; if (fault.cut) return request.socket.destroy(); if (fault.cutAfter) entry.cutAfter = true; else return send(fault.status, fault.body ?? { code: "RESOURCE_EXHAUSTED", message: fault.message ?? "slow down" }, fault.headers ?? {}); }
    let json = null;
    if (/json/.test(entry.type)) { try { json = JSON.parse(body.toString("utf8")); } catch { return send(400, { code: "INVALID_ARGUMENT", message: "no valid JSON" }); } entry.json = json; }

    if (method === "POST" && path === "/api-keys/v1/introspect") {
      const key = state.keys[json?.apiKey];
      if (!key) return send(401, { errors: [{ code: 0, message: "Invalid API Key" }] });
      const scopes = {};
      for (const right of key.rights) { const at = right.lastIndexOf(":"); (scopes[right.slice(0, at)] ??= []).push(right.slice(at + 1)); }
      return send(200, { name: key.name, authorizedUserId: key.owner, scopes: Object.entries(scopes).map(([name, operations]) => ({ name, operations, ...(/^(asset|creator-store|legacy)/.test(name) ? { userIds: ["*"] } : { universeIds: key.games === "*" ? ["*"] : key.games.map(String) }) })), enabled: key.enabled, expired: key.expired, expirationTimeUtc: key.until ?? null });
    }
    const key = state.keys[entry.key];
    if (!key || !key.enabled || key.expired) return send(401, { errors: [{ code: 0, message: "Invalid API Key" }] });
    // may(["a:x", "b:y"], game): one of the rights is enough, as the description says for places.
    const may = (rights, game) => { entry.right = rights; return [].concat(rights).some((right) => key.rights.has(right)) && (!game || key.games === "*" || key.games.includes(Number(game))); };
    const no = (right) => send(403, { code: "PERMISSION_DENIED", message: `The API key does not have the scope ${[].concat(right).join(" or ")} for this resource.` });
    const operation = (make) => { const id = `op-${state.nextOperation++}`; state.operations[id] = { left: state.polls, make }; return { path: `operations/${id}`, operationId: id, done: false }; };
    let m;

    if ((m = /^\/assets\/v1\/assets\/(\d+)$/.exec(path)) && method === "PATCH") {
      const id = Number(m[1]), found = placeOf(id), form = parts(body, entry.type);
      if (!form?.request) return send(400, { errors: { request: ["The request field is required."] }, title: "One or more validation errors occurred.", status: 400 });
      let wish; try { wish = JSON.parse(form.request.data.toString("utf8")); } catch { return send(400, { code: "INVALID_ARGUMENT", message: "request is no JSON" }); }
      entry.wish = wish;
      if (!found) return state.assets[id] ? send(200, state.assets[id]) : send(404, { code: "NOT_FOUND", message: "Asset not found." });
      const mask = url.searchParams.get("updateMask");
      if (mask) {
        if (!may("asset:write")) return no("asset:write");
        for (const field of mask.split(",")) {
          if (field === "icon") { const image = state.assets[Number(wish.icon?.split("/")[1])]; if (wish.icon && !image) return send(400, { code: "INVALID_ARGUMENT", message: "The icon must be an existing Image asset." }); if (image && image.wide !== image.high) return send(400, { code: "INVALID_ARGUMENT", message: "Icons must have square dimensions." }); found.place.icon = wish.icon; }
          else if (field === "previews") { for (const one of wish.previews ?? []) if (!state.assets[Number(one.asset?.split("/")[1])]) return send(400, { code: "INVALID_ARGUMENT", message: "Previews must be Image assets." }); found.place.previews = wish.previews; }
          else return send(400, { code: "INVALID_ARGUMENT", message: `Unknown field ${field}` });
        }
        return send(200, { path: `assets/${id}`, icon: found.place.icon, previews: found.place.previews });
      }
      if (wish.assetType !== "Place" || String(wish.assetId) !== String(id)) return send(400, { code: "INVALID_ARGUMENT", message: "assetType and assetId must name the place." });
      const right = wish.published === true ? ["universe:publish", "asset:write"] : ["universe-places:write", "asset:write"];
      if (!may(right, found.game.universe)) return no(right[0]);
      const file = form.fileContent, binary = file?.data.subarray(0, 8).toString("latin1") === "<roblox!";
      if (!file || !/^<roblox/.test(file.data.subarray(0, 7).toString("latin1"))) return send(400, { code: "INVALID_ARGUMENT", message: "Invalid file content." });
      if (file.type !== (binary ? "application/octet-stream" : "application/xml")) return send(400, { code: "INVALID_ARGUMENT", message: `Wrong content type ${file.type}.` });
      if (found.place.team) return send(200, operation(() => ({ error: { code: "ABORTED", message: "The place is open in an active Team Create session." } })));
      return send(200, operation(() => {
        const version = { number: found.place.versions.length + 1, published: wish.published === true, at: new Date().toISOString(), data: file.data, sum: createHash("sha256").update(file.data).digest("hex") };
        found.place.versions.push(version);
        return { response: { path: `assets/${id}`, revisionId: String(version.number), isPublished: version.published } };
      }));
    }
    if ((m = /^\/assets\/v1\/operations\/(.+)$/.exec(path)) && method === "GET") {
      const one = state.operations[m[1]];
      if (!may(["asset:write", "universe-places:write", "universe:publish"])) return no("asset:write");
      if (!one) return send(404, { code: "NOT_FOUND", message: "Operation not found." });
      if (one.left-- > 0) return send(200, { path: `operations/${m[1]}`, done: false });
      one.answer ??= one.make();
      return send(200, { path: `operations/${m[1]}`, done: true, ...one.answer });
    }
    if ((m = /^\/assets\/v1\/assets\/(\d+)\/versions$/.exec(path)) && method === "GET") {
      if (!may("asset:read")) return no("asset:read");
      const found = placeOf(Number(m[1]));
      return found ? send(200, { assetVersions: [...found.place.versions].reverse().slice(0, Number(url.searchParams.get("maxPageSize") ?? 8)).map((one) => ({ path: `assets/${m[1]}/versions/${one.number}`, createTime: one.at, ...(one.published ? { published: true } : {}) })) }) : send(404, { code: "NOT_FOUND", message: "Asset not found." });
    }
    if ((m = /^\/assets\/v1\/assets\/(\d+)\/versions:rollback$/.exec(path)) && method === "POST") {
      const found = placeOf(Number(m[1])), wanted = Number(json?.assetVersion?.split("/").pop());
      if (!found) return send(404, { code: "NOT_FOUND", message: "Asset not found." });
      if (!may(["universe-places:write", "asset:write"], found.game.universe)) return no("universe-places:write");
      const old = found.place.versions.find((one) => one.number === wanted);
      if (!old) return send(404, { code: "NOT_FOUND", message: "Asset Version not found." });
      found.place.versions.push({ ...old, number: found.place.versions.length + 1, published: false, at: new Date().toISOString() });
      return send(200, { path: `assets/${m[1]}/versions/${found.place.versions.length}` });
    }
    if ((m = /^\/assets\/v1\/assets\/(\d+)$/.exec(path)) && method === "GET") {
      if (!may("asset:read")) return no("asset:read");
      const found = placeOf(Number(m[1])), one = state.assets[Number(m[1])];
      if (found) return send(200, { path: `assets/${m[1]}`, assetType: "Place", icon: found.place.icon, previews: found.place.previews });
      if (!one) return send(404, { code: "NOT_FOUND", message: "Asset not found." });
      if (one.review-- <= 0) one.moderationResult = { moderationState: one.verdict };
      return send(200, { path: one.path, assetId: one.assetId, assetType: one.assetType, displayName: one.displayName, moderationResult: one.moderationResult });
    }
    if (path === "/assets/v1/assets" && method === "POST") {
      if (!may("asset:write")) return no("asset:write");
      const form = parts(body, entry.type); let wish;
      try { wish = JSON.parse(form.request.data.toString("utf8")); } catch { return send(400, { errors: { request: ["The request field is required."] }, title: "One or more validation errors occurred." }); }
      entry.wish = wish;
      const creator = wish.creationContext?.creator;
      if (!wish.displayName || wish.description === undefined || !(creator?.userId || creator?.groupId)) return send(400, { code: "INVALID_ARGUMENT", message: "displayName, description and creator are required." });
      const kinds = { Image: /^image\/(png|jpeg|bmp|tga)$/, Decal: /^image\//, Audio: /^audio\/(mpeg|ogg|wav|flac)$/, Model: /^model\/(fbx|gltf\+json|gltf-binary|x-rbxm)$/, Animation: /^model\/x-rbxm$/ };
      if (!kinds[wish.assetType]?.test(form.fileContent?.type ?? "")) return send(400, { code: "INVALID_ARGUMENT", message: `A file of the type ${form.fileContent?.type} does not fit ${wish.assetType}.` });
      const { data } = form.fileContent, png = data.subarray(1, 4).toString() === "PNG";
      return send(200, operation(() => {
        const id = state.nextAsset++, bad = /reject/i.test(form.fileContent.file ?? "");
        state.assets[id] = { path: `assets/${id}`, assetId: String(id), assetType: wish.assetType, displayName: wish.displayName, revisionId: "1", privacy: wish.creationContext.assetPrivacy, wide: png ? data.readUInt32BE(16) : 0, high: png ? data.readUInt32BE(20) : 0, review: state.review, verdict: bad ? "Rejected" : "Approved", moderationResult: { moderationState: "Reviewing" } };
        const { review, verdict, wide, high, privacy, ...shown } = state.assets[id];
        return { response: { "@type": "type.googleapis.com/roblox.open_cloud.assets.v1.Asset", ...shown } };
      }));
    }
    if ((m = /^\/cloud\/v2\/users\/(\d+)\/asset-quotas$/.exec(path)) && method === "GET") return may("asset:read") ? send(200, { assetQuotas: [{ path: `users/${m[1]}/asset-quotas/1`, quotaType: "RATE_LIMIT_UPLOAD", assetType: "AUDIO", usage: "3", capacity: "10", period: "MONTH", usageResetTime: "2027-01-01T00:00:00Z" }] }) : no("asset:read");

    if ((m = /^\/universes\/v1\/(\d+)\/places\/(\d+)\/versions$/.exec(path)) && method === "POST") {
      if (!may("universe-places:write", m[1])) return no("universe-places:write");
      return send(409, { code: "ABORTED", message: "the older way is not used by the kit" });
    }
    if (path === "/universes/v1/universes/create" && method === "POST") {
      if (!may("universe:write")) return no("universe:write");
      if (!json?.templatePlaceId) return send(400, { errors: { templatePlaceId: ["required"] } });
      const universe = 500 + Object.keys(state.games).length, place = universe + 1000;
      makeGame(universe, place, { visibility: json.isPublish ? "PUBLIC" : "PRIVATE" });
      return send(200, { universeId: universe, rootPlaceId: place });
    }
    if ((m = /^\/cloud\/v2\/universes\/(\d+):restartServers$/.exec(path)) && method === "POST") {
      if (!may("universe:write", m[1])) return no("universe:write");
      return json?.bleedOffDurationMinutes && !json.bleedOffServers ? send(400, { code: "INVALID_ARGUMENT", message: "bleedOffDurationMinutes needs bleedOffServers." }) : send(200, {});
    }
    if ((m = /^\/cloud\/v2\/universes\/(\d+)$/.exec(path))) {
      const game = state.games[m[1]];
      if (!game) return send(404, { code: "NOT_FOUND", message: "Universe not found." });
      if (method === "PATCH") { if (!may("universe:write", m[1])) return no("universe:write"); for (const field of (url.searchParams.get("updateMask") ?? "").split(",")) if (field in json) game[field] = json[field]; }
      const { places, universe, root, name, ...rest } = game;
      return send(200, { path: `universes/${universe}`, displayName: places[root].name, ...rest, description: places[root].description, [game.owner]: `${game.owner}s/77`, rootPlace: `universes/${universe}/places/${root}` });
    }
    if ((m = /^\/cloud\/v2\/universes\/(\d+)\/places\/(\d+)$/.exec(path))) {
      const place = state.games[m[1]]?.places[m[2]];
      if (!place) return send(404, { code: "NOT_FOUND", message: "Place not found." });
      if (method === "PATCH") {
        if (!may("universe.place:write", m[1])) return no("universe.place:write");
        if (place.team) return send(409, { code: "ABORTED", message: "The place is open in an active Team Create session." });
        const mask = url.searchParams.get("updateMask");
        if (!mask) return send(400, { code: "INVALID_ARGUMENT", message: "updateMask is required." });
        for (const field of mask.split(",")) { if (field === "displayName") place.name = json.displayName; else if (field in place || field === "serverSize") place[field] = json[field]; else return send(400, { code: "INVALID_ARGUMENT", message: `Unknown field ${field}` }); }
      }
      return send(200, { path: `universes/${m[1]}/places/${m[2]}`, displayName: place.name, description: place.description, serverSize: place.serverSize, root: true });
    }
    if ((m = /^\/cloud\/v2\/universes\/(\d+)\/places\/(\d+)(?:\/versions\/(\d+))?\/luau-execution-session-tasks$/.exec(path)) && method === "POST") {
      if (!may("universe.place.luau-execution-session:write", m[1])) return no("universe.place.luau-execution-session:write");
      const place = state.games[m[1]]?.places[m[2]];
      if (!place || (m[3] && !place.versions[m[3] - 1])) return send(404, { code: "NOT_FOUND", message: "Place version not found." });
      if (!/^\d+s$/.test(json?.timeout ?? "")) return send(400, { code: "INVALID_ARGUMENT", message: "timeout must look like 60s." });
      const id = `t${Object.keys(state.tasks).length + 1}`, at = `universes/${m[1]}/places/${m[2]}/versions/${m[3] ?? place.versions.length}/luau-execution-sessions/s1/tasks/${id}`;
      state.tasks[at] = { left: state.polls, script: json.script, done: settings.engine?.(json.script, place) };
      return send(200, { path: at, state: "PROCESSING", script: json.script, timeout: json.timeout });
    }
    if ((m = /^\/cloud\/v2\/(universes\/\d+\/places\/\d+\/versions\/\d+\/luau-execution-sessions\/[^/]+\/tasks\/[^/]+)(\/logs)?$/.exec(path)) && method === "GET") {
      const task = state.tasks[m[1]];
      if (!task) return send(404, { code: "NOT_FOUND", message: "Task not found." });
      const done = task.done ?? (/\berror\(/.test(task.script) ? { state: "FAILED", error: { code: "SCRIPT_ERROR", message: "TaskScript:1: boom" }, lines: [["OUTPUT", "before"], ["ERROR", "TaskScript:1: boom"]] } : { state: "COMPLETE", output: { results: [true] }, lines: [...task.script.matchAll(/print\("([^"]*)"\)/g)].map((one) => ["OUTPUT", one[1]]) });
      if (m[2]) {
        if (!may(["universe.place.luau-execution-session:read", "universe.place.luau-execution-session:write"])) return no("universe.place.luau-execution-session:read");
        const from = Number(url.searchParams.get("pageToken") ?? 0), page = done.lines.slice(from, from + 2); // two lines a page, so that turning pages is tested
        return send(200, { luauExecutionSessionTaskLogs: [{ path: `${m[1]}/logs/1`, structuredMessages: page.map(([messageType, message]) => ({ messageType, message, createTime: "2026-12-23T00:00:00Z" })) }], ...(from + 2 < done.lines.length ? { nextPageToken: String(from + 2) } : {}) });
      }
      if (task.left-- > 0) return send(200, { path: m[1], state: "PROCESSING" });
      return send(200, { path: m[1], state: done.state, ...(done.error ? { error: done.error } : { output: done.output }) });
    }

    if ((m = /^\/analytics-query-api\/v1\/universes\/(\d+)\/(metrics|dimension-values)$/.exec(path)) && method === "POST") {
      if (!may("universe.analytics:read", m[1])) return send(401, { message: "Unauthorized" });
      for (const field of m[2] === "metrics" ? ["metric", "granularity", "startTime", "endTime"] : ["metric", "dimensions", "startTime", "endTime"]) if (!json?.[field]) return send(400, { done: true, error: { code: 2001, message: `${field} is required` } });
      const name = m[2] === "metrics" ? [json.metric, ...(json.breakdown ?? [])].join("/") : `values/${json.metric}`, series = state.numbers[name];
      const answer = { done: true, path: `v1/universes/${m[1]}/operations/${m[2]}/x`, metadata: { createdTime: "2026-12-23T00:00:00Z" }, response: { values: series ?? [] } };
      if (state.slowNumbers) { state.operations[`n-${name}`] = { left: 1, answer }; return send(202, { path: `v1/universes/${m[1]}/operations/metrics/${encodeURIComponent(`n-${name}`)}`, done: false, metadata: {} }); }
      return send(200, answer);
    }
    if ((m = /^\/analytics-query-api\/v1\/universes\/\d+\/operations\/[a-z-]+\/(.+)$/.exec(path)) && method === "GET") { const one = state.operations[decodeURIComponent(m[1])]; return !one ? send(404, {}) : one.left-- > 0 ? send(202, { path: path.replace("/analytics-query-api/", ""), done: false }) : send(200, one.answer); }
    if ((m = /^\/analytics-benchmark\/v1\/universes\/(\d+)\/benchmarks$/.exec(path)) && method === "POST") {
      if (!may("universe.analytics:read", m[1])) return send(403, { message: "Forbidden" });
      const band = state.bands[json.metric];
      return send(200, { result: band ? { values: Object.entries(band).map(([percentile, value]) => ({ breakdownValue: [{ dimension: "Percentile", value: percentile }], dataPoints: [{ time: json.endTime, value, metadata: { benchmarkType: "BENCHMARK_TYPE_GENRE", genre: "general" } }] })) } : {}, availableTypes: band ? ["BENCHMARK_TYPE_GENRE"] : [], objective: "BENCHMARK_OBJECTIVE_MAXIMIZE" });
    }
    if (path === "/toolbox-service/v2/assets:search" && method === "POST") {
      if (!may("creator-store-product:read")) return no("creator-store-product:read");
      const rows = state.store.filter((one) => one.asset.name.toLowerCase().includes((json.query ?? "").toLowerCase()) && (!json.includeOnlyVerifiedCreators || one.creator.verified));
      return send(200, { creatorStoreAssets: rows, totalResults: rows.length });
    }
    if ((m = /^\/toolbox-service\/v2\/assets\/(\d+)$/.exec(path)) && method === "GET") { const one = state.store.find((row) => String(row.asset.id) === m[1]); return one ? send(200, one) : send(404, { title: "Not Found", status: 404 }); }
    if ((m = /^\/asset-delivery-api\/v1\/assetId\/(\d+)$/.exec(path)) && method === "GET") {
      if (!may("legacy-asset:manage")) return no("legacy-asset:manage");
      return state.files[m[1]] ? send(200, { location: `http://127.0.0.1:${server.address().port}/cdn/${m[1]}` }) : send(404, { errors: [{ code: 0, message: "Request asset was not found" }] });
    }
    if ((m = /^\/(developer-products\/v2|game-passes\/v1)\/universes\/(\d+)\/(developer-products|game-passes)\/creator$/.exec(path)) && method === "GET") return send(200, { [m[3] === "game-passes" ? "gamePasses" : "developerProducts"]: state.games[m[2]]?.[m[3]] ?? [] });
    return send(404, { errors: [{ code: 0, message: `The stand-in does not know ${method} ${path}` }] });
  });
  await new Promise((ready) => server.listen(0, "127.0.0.1", ready));
  return {
    state, key: KEY, url: `http://127.0.0.1:${server.address().port}`, log: state.log,
    game: (universe) => state.games[universe], makeGame,
    next: (fault) => state.faults.push({ times: 1, ...fault }),
    close: () => new Promise((done) => { server.closeAllConnections?.(); server.close(done); }),
  };
}
