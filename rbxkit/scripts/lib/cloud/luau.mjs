// Runs a script inside the real engine on the computers of Roblox, against a saved version of the place.
// What it does not do: nothing falls, no script of the game starts by itself, there is no player and no picture.
// Limits and format: https://create.roblox.com/docs/cloud/reference/features/luau-execution (page of 18 December 2026).
//   const task = await runLuau(cloud, { universe, place, version, script, seconds })
//   task -> { state: "COMPLETE" | "FAILED" | "CANCELLED", results, error, lines: [{ kind, text }], path, seconds }
const LARGEST = 4_000_000;
const RIGHT = "universe.place.luau-execution-session:write";
const WAITING = new Set([undefined, "STATE_UNSPECIFIED", "QUEUED", "PROCESSING"]);

export async function runLuau(cloud, { universe, place, version, script, seconds = 120 }) {
  if (Buffer.byteLength(script) > LARGEST) throw Object.assign(new Error("The script is larger than 4 MB. Roblox does not take it."), { cloud: true });
  const where = `/cloud/v2/universes/${universe}/places/${place}${version ? `/versions/${version}` : ""}/luau-execution-session-tasks`;
  const start = Date.now();
  let task = await cloud.send("POST", where, { json: { script, timeout: `${Math.min(300, Math.max(1, Math.round(seconds)))}s` }, right: RIGHT, game: universe, what: version ? `version ${version} of the place ${place}` : `the place ${place} in the game ${universe}` });
  const { path } = task;
  if (WAITING.has(task.state)) task = await cloud.poll(`/cloud/v2/${path}`, (answer) => !WAITING.has(answer.state), { limit: seconds + 180, right: RIGHT, what: "the script that was started" });
  const lines = await readLog(cloud, path);
  return { path, state: task.late ? "LATE" : task.state, results: task.output?.results ?? [], error: task.error ?? null, lines, seconds: Math.round((Date.now() - start) / 100) / 10 };
}

export async function readLog(cloud, path) {
  const lines = [];
  for (let token = ""; ; ) {
    const page = await cloud.get(`/cloud/v2/${path}/logs?view=STRUCTURED&maxPageSize=10000${token ? `&pageToken=${encodeURIComponent(token)}` : ""}`, { right: "universe.place.luau-execution-session:read", what: "the log. Roblox keeps results for 24 hours; the log" });
    for (const block of page.luauExecutionSessionTaskLogs ?? []) {
      if (block.structuredMessages?.length) lines.push(...block.structuredMessages.map((one) => ({ kind: { ERROR: "error", WARNING: "warning" }[one.messageType] ?? "say", text: one.message ?? "" })));
      else lines.push(...(block.messages ?? []).map((text) => ({ kind: "say", text })));
    }
    token = page.nextPageToken;
    if (!token) return lines;
  }
}

const MEANS = {
  SCRIPT_ERROR: "the script itself stopped with a mistake",
  DEADLINE_EXCEEDED: "the script took longer than allowed",
  OUTPUT_SIZE_LIMIT_EXCEEDED: "the script gave back more than 4 MB",
  INTERNAL_ERROR: "Roblox itself had a fault, try again",
};
export const meaning = (error) => (error ? `${MEANS[error.code] ?? error.code ?? "unknown reason"}${error.message ? `: ${error.message}` : ""}` : "");
