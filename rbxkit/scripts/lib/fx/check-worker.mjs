// One of several workers that check effects at the same time (rbx effects --check). Gets a name, gives the result, ends at null.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { parentPort, workerData } from "node:worker_threads";
import { checkEffect } from "./check.mjs";

const { effects, limits } = JSON.parse(readFileSync(join(workerData.kit, "data", "effects.json"), "utf8"));
parentPort.on("message", (id) => {
  if (id === null) return parentPort.close();
  const effect = effects.find((one) => one.id === id);
  parentPort.postMessage(checkEffect(effect, limits, { pictures: workerData.pictures }));
});
