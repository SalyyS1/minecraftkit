// From the Lighting settings of a place to plain numbers for a picture: sun, sky, air, glow, colours.
// Shared by the picture maker (Node) and the walk page (browser): no imports from Node here.
//
//   const light = lightOf(scene.lighting)           all numbers a picture needs, in linear light (1 = a white wall in full sun or so)
//   skyAt(light, x, y, z, out)                      colour of the sky in a direction (unit vector), without clouds, sun disc and stars
//   const other = withMood(scene.lighting, mood)    the settings of a mood laid over the settings of the place
//
// The sizes were measured on pictures of test places (grey cards, columns at growing distance, lamps seen from above) that
// other programs drew; the formulas are our own fit. What was measured: sunlight is 0.36 for each point of Brightness, a lamp
// 0.73 for each point and flat up to 70 percent of its range, haze grows with Density to the power 3.7, the day sky stays the
// same between 6:27 and 17:33 and turns within half an hour, hazy air keeps its brightness at night. Nothing here was compared with real Roblox Studio.
import { clamp, lin3, mix, smooth } from "./maths.mjs";

export const SUN = 0.36, MOON = 0.075, LAMP = 0.73;
// Day sky from the horizon to the top: degrees above the horizon, then red, green, blue in linear light.
export const DAY = [
  [0, 0.23, 0.45, 0.525], [2, 0.19, 0.405, 0.48], [5, 0.17, 0.38, 0.475], [8, 0.14, 0.39, 0.53], [12, 0.115, 0.38, 0.575], [20, 0.1, 0.33, 0.55],
  [30, 0.088, 0.28, 0.5], [45, 0.074, 0.21, 0.43], [90, 0.06, 0.16, 0.36],
];
const NIGHT_LOW = [0.006, 0.011, 0.02], NIGHT_HIGH = [0.0025, 0.005, 0.0105], AIR = [0.143, 0.363, 0.541];

// Where the sun stands: x east, y up. The formula is the old public one of the engine (earth tilt 23.5 degrees).
export function sunDirection(time, latitude) {
  const a = (Math.PI * 2 * time) / 24, tilt = ((23.5 - latitude) * Math.PI) / 180;
  return [Math.sin(a), -Math.cos(a) * Math.cos(tilt), Math.cos(a) * Math.sin(tilt)];
}

export function lightOf(L = {}) {
  const time = (((L.time ?? 14) % 24) + 24) % 24, sunDir = sunDirection(time, L.latitude ?? 0);
  const day = smooth(5.95, 6.45, time) * (1 - smooth(17.55, 18.05, time));
  const dusk = Math.max(0, 1 - Math.abs(time - 6.1) / 0.9) + Math.max(0, 1 - Math.abs(time - 17.95) / 0.9);
  const bySun = sunDir[1] > 0 && day > 0.02, dir = bySun ? sunDir.slice() : [-sunDir[0], -sunDir[1], -sunDir[2]];
  if (dir[1] < 0.035) { dir[1] = 0.035; const l = Math.hypot(...dir); dir.forEach((v, i) => (dir[i] = v / l)); }
  const power = L.brightness ?? 2, top = lin3(L.shiftTop ?? [0, 0, 0]), low = lin3(L.shiftBottom ?? [0, 0, 0]);
  const strength = bySun ? SUN * day * smooth(-0.02, 0.06, sunDir[1]) : MOON * smooth(0.02, 0.6, dir[1]) * (1 - day);
  const sun = [0, 1, 2].map((c) => power * strength * (1 + top[c] * 0.55));
  const a = L.atmosphere, haze = a?.haze ?? 0, hazy = 1 - Math.exp(-0.6 * haze), glare = a?.glare ?? 0;
  const color = a ? lin3(a.color) : [1, 1, 1], decay = a ? lin3(a.decay) : [1, 1, 1];
  const night = 1 - day, air = AIR.map((v, c) => v * day + NIGHT_LOW[c] * night);
  // how strongly haze covers the sky: divided by the height above the horizon
  const byDay = haze > 0 ? 0.026 * Math.exp(0.7 * (haze - 1) + 0.4 * (haze - 1) ** 2 * (haze > 1 ? 1 : -1)) * smooth(0, 0.6, haze) * (1 + 3.6 * smooth(1.8, 2.35, haze)) : 0; // from about 2 on it climbs up the whole sky
  const byNight = haze > 0 ? 0.57 * Math.log(1 + Math.exp(3.6 * (haze - 1.85))) * smooth(0, 0.6, haze) : 0, band = byDay * day + byNight * night; // the dark sky is covered far sooner
  const light = {
    time, day, night, dusk: clamp(dusk), sunDir, dir, bySun, sun, back: low.map((v) => v * 0.12 * power * (bySun ? day : 0.2)),
    ambient: lin3(L.ambient ?? [0.27, 0.27, 0.27]), outdoor: lin3(L.outdoor ?? [0.27, 0.27, 0.27]),
    env: [0, 0, 0], envDiffuse: L.diffuse ?? 1, envSpecular: L.specular ?? 1, shadows: L.shadows !== false && power > 0, softness: clamp(L.softness ?? 0.2, 0, 1),
    color, decay, haze, hazy, glare, band, air, dust: AIR.slice(), // air: what lies between without Haze, dark at night; dust: with Haze, the same by day and night
    fogColor: air.map((v, c) => v * mix(1, color[c], hazy)), density: a ? 0.0767 * (a.density ?? 0) ** 3.7 : 0, offset: a?.offset ?? 0,
    fog: !a && L.fog && L.fog.far < 20000 ? { color: lin3(L.fog.rgb), near: L.fog.near, far: Math.max(L.fog.near + 1, L.fog.far) } : null,
    exposure: 2 ** (L.exposure ?? 0),
    disc: { sun: L.sky?.sun ?? 11, moon: L.sky?.moon ?? 11, stars: L.sky?.stars ?? 3000, shown: L.sky?.bodies !== false },
    clouds: L.clouds ? { cover: L.clouds.cover, density: L.clouds.density, color: lin3(L.clouds.rgb) } : null,
    bloom: L.bloom ? { intensity: L.bloom.intensity, size: L.bloom.size, threshold: L.bloom.threshold } : { intensity: 0.4, size: 24, threshold: 2.4 },
    rays: L.rays ?? null, focus: L.focus ?? null, blur: L.blur ?? 0, retro: L.grading === "Retro",
    colors: (L.colors ?? []).map((c) => ({ brightness: c.brightness ?? 0, contrast: c.contrast ?? 0, saturation: c.saturation ?? 0, tint: c.tint ?? [1, 1, 1] })),
  };
  // light of the whole sky on a wall: a few directions, the upper ones count more
  const seen = [0, 0, 0], sum = [0, 0, 0], shining = { ...light, band: byDay * day + byNight * night * 0.008 }; // hazy air at night is seen, but gives hardly any light
  for (const [h, w] of [[4, 0.18], [14, 0.24], [30, 0.28], [60, 0.3]]) for (const side of [0, 1, 2, 3]) {
    const e = (h * Math.PI) / 180, p = (side * Math.PI) / 2 + 0.4;
    skyAt(shining, Math.cos(p) * Math.cos(e), Math.sin(e), Math.sin(p) * Math.cos(e), seen);
    for (let c = 0; c < 3; c++) sum[c] += (seen[c] * w) / 4;
  }
  light.env = sum.map((v) => v * 1.18 * light.envDiffuse);
  light.mean = sum;
  return light;
}

export function skyAt(light, x, y, z, out) {
  const el = Math.asin(clamp(y, -1, 1)) * 57.2958, e = Math.max(0, el);
  let i = 1;
  while (i < DAY.length - 1 && e > DAY[i][0]) i++;
  const a = DAY[i - 1], b = DAY[i], t = clamp((e - a[0]) / (b[0] - a[0])), up = clamp(e / 50), n = light.night, d = light.day;
  let r = (a[1] + (b[1] - a[1]) * t) * d + (NIGHT_LOW[0] + (NIGHT_HIGH[0] - NIGHT_LOW[0]) * up) * n;
  let g = (a[2] + (b[2] - a[2]) * t) * d + (NIGHT_LOW[1] + (NIGHT_HIGH[1] - NIGHT_LOW[1]) * up) * n;
  let l = (a[3] + (b[3] - a[3]) * t) * d + (NIGHT_LOW[2] + (NIGHT_HIGH[2] - NIGHT_LOW[2]) * up) * n;
  const s = light.sunDir, flat = Math.hypot(x, z) * Math.hypot(s[0], s[2]), toSun = flat > 1e-4 ? (x * s[0] + z * s[2]) / flat : 0;
  if (light.dusk > 0) { // a warm strip where the sun rises and sets
    const w = light.dusk * Math.exp(-e / 9) * (0.35 + 0.65 * Math.max(0, toSun)) * 0.5;
    r += 0.22 * w; g += 0.07 * w; l += 0.05 * w;
  }
  if (light.band > 0) {
    const w = 1 - Math.exp(-light.band / Math.max(0.004, Math.sin(e / 57.2958))), k = hazeColor(light, toSun);
    r += (k[0] - r) * w; g += (k[1] - g) * w; l += (k[2] - l) * w;
  }
  out[0] = r; out[1] = g; out[2] = l;
  return out;
}
// Colour of the hazy air in a direction. Without Glare it is dust in the tone of Color. With Glare the air itself shines: half in the
// tone of Color towards the sun, wholly in the tone of Decay on the other side, and only channels stronger than about 0.64 take part,
// so a pale orange Decay gives an orange sky. (Fitted to eight test skies of another renderer, four directions each.)
const tint = [0, 0, 0], GREY = [0.184, 0.242, 0.347], FULL = 0.82;
const shining = (v) => clamp((Math.max(0, v) ** (1 / 2.2) - 0.64) / 0.36) ** 1.15;
export function hazeColor(light, toSun) {
  const g = Math.min(1.1, 1.227 * (1 - Math.exp(-2.25 * light.glare))) * light.day, near = 0.72 * Math.sqrt(clamp((toSun + 0.35) / 1.3));
  for (let c = 0; c < 3; c++) {
    const dust = mix(light.dust[c], GREY[c], Math.min(1, g)) * light.color[c];
    tint[c] = dust + g * mix(shining(light.decay[c]), shining(light.color[c]), near) * Math.max(0, FULL - dust);
  }
  return tint;
}

// The curve from light to screen. Bright light rolls off softly, dark stays dark.
export const curve = (x) => clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14));

// ---------------------------------------------------------------------------------------------- moods
const three = (c, usual) => {
  if (c === undefined || c === null) return usual;
  if (typeof c === "string") { const h = c.replace("#", ""); return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255); }
  const list = Array.isArray(c) ? c : [c.r ?? c.R, c.g ?? c.G, c.b ?? c.B];
  return list.some((v) => v > 1.001) ? list.map((v) => v / 255) : list.slice();
};
const PLAIN = {
  ClockTime: "time", GeographicLatitude: "latitude", Brightness: "brightness", ExposureCompensation: "exposure", EnvironmentDiffuseScale: "diffuse", EnvironmentSpecularScale: "specular",
  GlobalShadows: "shadows", ShadowSoftness: "softness", LightingStyle: "style", PrioritizeLightingQuality: "quality", Technology: "technology",
};
const COLOR = { Ambient: "ambient", OutdoorAmbient: "outdoor", ColorShift_Top: "shiftTop", ColorShift_Bottom: "shiftBottom" };
const lower = (list, item) => Object.fromEntries(list.filter((k) => item[k] !== undefined).map((k) => [k[0].toLowerCase() + k.slice(1), item[k]]));

// Accepts a mood with the names of Roblox: { Lighting: {…}, Atmosphere: {…}, BloomEffect: {…}, ColorCorrectionEffect: {…}, SunRaysEffect, Sky, Clouds }, or the short ones of data/moods.json (Bloom, Color, SunRays).
// Colours may be 0 to 255, 0 to 1 or "#rrggbb". What the mood does not name is switched off, as the kit does when it applies a mood.
export function withMood(base = {}, mood) {
  if (!mood) return base;
  if (mood.time !== undefined && !mood.Lighting) return { ...base, ...mood }; // already in the short form of the scene file
  const find = (...names) => { for (const n of names) if (mood[n]) return mood[n]; return null; };
  const on = (item) => item && item.Enabled !== false ? item : null;
  const props = mood.Lighting ?? mood.lighting ?? {}, out = { ...base, colors: [] };
  for (const key of ["atmosphere", "bloom", "rays", "focus", "blur", "grading", "clouds"]) delete out[key];
  for (const [from, to] of Object.entries(PLAIN)) if (props[from] !== undefined) out[to] = props[from];
  for (const [from, to] of Object.entries(COLOR)) if (props[from] !== undefined) out[to] = three(props[from]);
  const clock = /^(\d+):(\d+)(?::(\d+))?$/.exec(props.TimeOfDay ?? mood.TimeOfDay_for_place_files ?? "");
  if (props.ClockTime === undefined && clock) out.time = Number(clock[1]) + Number(clock[2]) / 60;
  if (mood.LightingStyle && /^(Soft|Realistic)/.test(mood.LightingStyle)) out.style = mood.LightingStyle.split(" ")[0];
  out.fog = props.FogEnd !== undefined ? { rgb: three(props.FogColor, [0.75, 0.75, 0.75]), near: props.FogStart ?? 0, far: props.FogEnd } : { rgb: [0.75, 0.75, 0.75], near: 0, far: 100000 };
  const air = on(find("Atmosphere", "atmosphere"));
  if (air) out.atmosphere = { density: air.Density ?? air.density ?? 0.395, offset: air.Offset ?? air.offset ?? 0, color: three(air.Color ?? air.color, [0.78, 0.66, 0.42]), decay: three(air.Decay ?? air.decay, [0.36, 0.24, 0.05]), glare: air.Glare ?? air.glare ?? 0, haze: air.Haze ?? air.haze ?? 0 };
  const bloom = on(find("BloomEffect", "Bloom"));
  if (bloom) out.bloom = { intensity: 1, size: 24, threshold: 0.95, ...lower(["Intensity", "Size", "Threshold"], bloom) };
  const rays = on(find("SunRaysEffect", "SunRays"));
  if (rays) out.rays = { intensity: 0.25, spread: 1, ...lower(["Intensity", "Spread"], rays) };
  const colors = find("ColorCorrectionEffect", "ColorCorrection", "Colors", "Color");
  for (const c of Array.isArray(colors) ? colors : colors ? [colors] : []) if (on(c)) out.colors.push({ brightness: c.Brightness ?? 0, contrast: c.Contrast ?? 0, saturation: c.Saturation ?? 0, tint: three(c.TintColor, [1, 1, 1]) });
  const sky = find("Sky"), clouds = on(find("Clouds")), grading = on(find("ColorGradingEffect"));
  if (sky) out.sky = { ...(base.sky ?? {}), sun: sky.SunAngularSize ?? base.sky?.sun ?? 11, moon: sky.MoonAngularSize ?? base.sky?.moon ?? 11, stars: sky.StarCount ?? base.sky?.stars ?? 3000, bodies: sky.CelestialBodiesShown ?? true };
  if (clouds) out.clouds = { cover: clouds.Cover ?? 0.5, density: clouds.Density ?? 0.7, rgb: three(clouds.Color, [1, 1, 1]) };
  if (grading) out.grading = grading.TonemapperPreset;
  return out;
}
