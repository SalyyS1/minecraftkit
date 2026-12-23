// The line that brings the kit to a computer. Texts everywhere say "npx rbxkit"; what the person reads goes through spoken().
// As long as kit.json says "npm": false, the package is not in the npm registry. Then it is fetched from the website, where site/make.mjs puts it.
// After the first `npm publish`: set "npm" to true, make the site again, and change the line in both README files (a test compares them).
import { readFileSync } from "node:fs";

export const { version, npm } = JSON.parse(readFileSync(new URL("../../../kit.json", import.meta.url), "utf8"));
export const PAGE = "https://salyys1.github.io/minecraftkit/roblox/";
export const ARCHIVE = `rbxkit-${version}.tgz`;
export const START = npm ? "npx rbxkit" : `npx -y ${PAGE}${ARCHIVE}`;
// "@latest" cannot be asked of an address with a version in it, so there the page is named, which always shows the newest line.
export const spoken = (text) => (npm ? text : text.replaceAll("npx rbxkit@latest", PAGE).replaceAll("npx rbxkit", START));
