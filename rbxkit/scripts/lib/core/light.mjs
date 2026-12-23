// gen/light.json (written by the world, w:mood("golden")) -> gen/Lighting.model.json, which default.project.json puts into the place.
// gen/light.json has the form of a Rojo project node:
//   { "mood": "golden", "Lighting": { "$className": "Lighting", "$properties": {…}, "Atmosphere": { "$className": "Atmosphere", "$properties": {…} }, … } }
// A model file of its own keeps default.project.json free for the person: single values written there under "$properties" win.

function time(hours) {
  const minutes = Math.round((((hours % 24) + 24) % 24) * 60) % 1440, two = (n) => String(n).padStart(2, "0");
  return `${two(Math.floor(minutes / 60))}:${two(minutes % 60)}:00`;
}

function model({ $className, $properties = {}, ...children }) {
  const { ClockTime, ...properties } = $properties;
  if (ClockTime !== undefined) properties.TimeOfDay ??= time(ClockTime); // a place file does not keep ClockTime
  return { className: $className, properties, children: Object.entries(children).filter(([name]) => !name.startsWith("$")).map(([name, child]) => ({ name, ...model(child) })) };
}

export function lightingModel(light) {
  const made = model({ $className: "Lighting", ...light.Lighting }), own = made.properties;
  own.LightingStyle ??= "Realistic";
  own.PrioritizeLightingQuality ??= true;
  own.Technology ??= own.LightingStyle === "Realistic" ? "Future" : "ShadowMap"; // the old name of the same choice, for programs that do not know the new one
  own.GlobalShadows ??= true;
  return made;
}

const node = (type, properties) => ({ $className: type, $properties: properties });
// A project whose world has set no mood gets a light that was chosen, not the one of an empty Baseplate.
export const PLAIN = {
  mood: "plain",
  Lighting: {
    ...node("Lighting", { ClockTime: 15.6, GeographicLatitude: 18, Brightness: 2.5, Ambient: [0.3, 0.28, 0.3], OutdoorAmbient: [0.46, 0.45, 0.5], ColorShift_Top: [1, 0.93, 0.78], EnvironmentDiffuseScale: 1, EnvironmentSpecularScale: 1, ExposureCompensation: 0, ShadowSoftness: 0.2 }),
    Atmosphere: node("Atmosphere", { Density: 0.3, Offset: 0.2, Color: [0.89, 0.84, 0.78], Decay: [0.55, 0.48, 0.5], Glare: 0.2, Haze: 1.4 }),
    Sky: node("Sky", { SunAngularSize: 14, MoonAngularSize: 9, StarCount: 2500 }),
    Bloom: node("BloomEffect", { Intensity: 0.7, Size: 28, Threshold: 1.6 }),
    Color: node("ColorCorrectionEffect", { Contrast: 0.06, Saturation: 0.12, TintColor: [1, 0.97, 0.93] }),
    SunRays: node("SunRaysEffect", { Intensity: 0.05, Spread: 0.6 }),
  },
};
