// A helper thread of the picture maker: it owns a Painter and does the pieces of each step together with the main thread.
import { parentPort, workerData } from "node:worker_threads";
import { Painter } from "./paint.mjs";

const painter = new Painter();
painter.counter = new Int32Array(workerData.counter);
parentPort.on("message", (message) => {
  try {
    if (message.world) painter.setWorld(message.world);
    else if (message.look) painter.setLook(message.look);
    else if (message.grass) painter.world.grassNet = message.grass.net;
    else { painter.run(message); parentPort.postMessage("done"); }
  } catch (error) { parentPort.postMessage({ error: `${error.stack ?? error}` }); }
});
