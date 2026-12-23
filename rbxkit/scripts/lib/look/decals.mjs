// Pictures that every Roblox installation holds (rbxasset://), drawn by code. Shared by the picture maker (Node) and the walk page (browser).
//   decalImage("rbxasset://textures/face.png")      { w, h, data } RGBA, or null: a picture from the internet that nobody may load here
import { blank, box as drawBox } from "./letters.mjs";

export function decalImage(tex) {
  const name = tex.toLowerCase();
  if (name.endsWith("face.png")) {
    const image = blank(128, 128), black = [12, 12, 14];
    drawBox(image, { x: 41, y: 38, w: 11, h: 25, color: black, round: 6 }); drawBox(image, { x: 76, y: 38, w: 11, h: 25, color: black, round: 6 });
    for (let i = 0; i <= 26; i++) { const a = Math.PI * (0.13 + (0.74 * i) / 26), w = 3 + 4.4 * Math.sin((i / 26) * Math.PI); drawBox(image, { x: 64 + Math.cos(a) * 31 - w, y: 62 + Math.sin(a) * 25 - w, w: w * 2, h: w * 2, color: black, round: w }); }
    return image;
  }
  if (name.includes("stud")) { const image = blank(64, 64, [150, 150, 150, 255]); for (const [x, y] of [[16, 16], [48, 16], [16, 48], [48, 48]]) { drawBox(image, { x: x - 10, y: y - 9, w: 21, h: 21, color: [96, 96, 96], alpha: 0.8, round: 11 }); drawBox(image, { x: x - 10, y: y - 11, w: 20, h: 20, color: [176, 176, 176], round: 10 }); } return image; }
  if (name.startsWith("rbxasset:") && (name.includes("checker") || name.includes("grid"))) { const image = blank(64, 64, [235, 235, 235, 255]); drawBox(image, { x: 0, y: 0, w: 32, h: 32, color: [150, 150, 150] }); drawBox(image, { x: 32, y: 32, w: 32, h: 32, color: [150, 150, 150] }); return image; }
  return null;
}
