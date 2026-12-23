// The list Kit/Client/Lists/Pictures for pictures that lie on this computer: only for looking at screens before the upload.
//   const { text, count } = localPictures(kitRoot, folder)      folder/icons/sunny.png is the picture "icons/sunny"; own pictures count too
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { walk } from "../core/files.mjs";

export function localPictures(kit, folder) {
  const { icons } = JSON.parse(readFileSync(join(kit, "data", "pictures.json"), "utf8")), here = walk(folder).filter((file) => file.endsWith(".png")).map((file) => file.slice(0, -4));
  const lines = here.map((name) => `\t\t[${JSON.stringify(name)}] = ${JSON.stringify(`file://${join(folder, `${name}.png`).replaceAll("\\", "/")}`)},`);
  const sheets = Object.entries(icons).filter(([style]) => here.includes(`icons/${style}`)).map(([style, places]) => `\t\t${style} = { ${Object.entries(places).map(([name, place]) => `${name} = { ${place.join(", ")} }`).join(", ")} },`);
  return { count: here.length, text: `--!strict\nreturn {\n\tpictures = {\n${lines.join("\n")}\n\t},\n\ticons = {\n${sheets.join("\n")}\n\t},\n} :: { pictures: { [string]: string }, icons: { [string]: { [string]: { number } } } }\n` };
}
