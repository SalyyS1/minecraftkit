// The finished place file: does it still fit the files, is it open in Studio, did somebody save into it from Studio?
import { existsSync, readFileSync, statSync } from "node:fs";
import { hash, stateOf } from "./files.mjs";
import { readReport } from "./report.mjs";

export const sumOf = (path) => { try { return hash(readFileSync(path)); } catch { return null; } };

// Studio lays NAME.rbxl.lock beside a place it has open and removes it when the place is closed.
export function placeState({ root, place }) {
  const made = readReport(root).make, exists = existsSync(place), lock = `${place}.lock`;
  const open = existsSync(lock) ? statSync(lock).mtimeMs : 0;
  return {
    exists, made,
    fits: exists && Boolean(made?.ok) && made.state === stateOf(root),
    savedInStudio: exists && Boolean(made?.sum) && sumOf(place) !== made.sum, // somebody else wrote the file after rbx make
    open: open > 0,
    openIsOld: open > 0 && exists && Boolean(made?.placeAt) && open < new Date(made.placeAt).getTime(),
  };
}
