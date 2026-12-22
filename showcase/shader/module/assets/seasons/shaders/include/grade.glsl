#version 330
// Season Shaders: season colours on terrain.
// Needs fog.glsl, globals.glsl, seasons:config.glsl and seasons:signal.glsl first.

// Terrain shaders are not told which block they draw. But only plants get a green
// biome tint, so a green vertex colour means grass, leaves, vines and ferns.
bool seasons_is_green(vec3 tint) {
    return tint.g > 1.07 * tint.r && tint.g > 1.07 * tint.b;
}

// Swaps the green biome tint for a season tint and keeps the shading that is baked in.
vec3 seasons_foliage(vec3 tint, vec3 world, vec3 normal, bool leaves, vec4 w) {
    float shade = tint.g / 0.72;
    float patches = seasons_noise(world.xz / 8.0, 127);      // one value per tree, roughly
    float detail = seasons_noise(world.xz / 2.0 + world.y * 0.5, 511);
    vec3 spring, summer, autumn, winter;
    if (leaves) {
        spring = mix(vec3(0.62, 0.86, 0.36), vec3(0.80, 0.92, 0.42), patches);
        summer = mix(vec3(0.27, 0.62, 0.20), vec3(0.45, 0.74, 0.22), patches);
        vec3 ember = mix(vec3(1.25, 0.36, 0.12), vec3(1.40, 0.62, 0.14), detail);
        autumn = mix(ember, vec3(1.50, 1.02, 0.24), smoothstep(0.42, 0.62, patches));
        winter = mix(vec3(0.52, 0.72, 0.72), vec3(0.88, 1.06, 1.14), detail);
        winter = mix(winter, vec3(1.25, 1.36, 1.48), step(0.5, normal.y));
    } else {
        spring = mix(vec3(0.60, 0.84, 0.36), vec3(0.74, 0.90, 0.44), patches);
        summer = mix(vec3(0.38, 0.70, 0.24), vec3(0.58, 0.78, 0.28), patches);
        autumn = mix(vec3(1.02, 0.72, 0.28), vec3(0.84, 0.78, 0.32), patches);
        winter = mix(vec3(0.78, 0.90, 0.96), vec3(1.10, 1.20, 1.30), smoothstep(0.3, 0.7, detail));
    }
    vec3 target = seasons_pick(w, tint / shade, spring, summer, autumn, winter);
    return mix(tint, target * shade, SEASONS_GRADE);
}

// Final colour balance: separate tints for shadows and highlights, plus saturation.
vec3 seasons_grade(vec3 color, vec4 w) {
    float luma = dot(color, vec3(0.2126, 0.7152, 0.0722));
    vec3 low = seasons_pick(w, vec3(1.0), vec3(1.03, 0.98, 1.06), vec3(0.94, 1.02, 1.04), vec3(1.05, 0.95, 0.97), vec3(0.84, 0.95, 1.18));
    vec3 high = seasons_pick(w, vec3(1.0), vec3(1.06, 1.01, 1.01), vec3(1.07, 1.03, 0.92), vec3(1.09, 1.00, 0.86), vec3(0.96, 1.00, 1.06));
    float saturation = dot(w, vec4(1.06, 1.14, 1.08, 0.86)) + 1.0 - dot(w, vec4(1.0));
    vec3 graded = max(mix(vec3(luma), color, saturation), 0.0) * mix(low, high, smoothstep(0.05, 0.75, luma));
    // Snow nights: the game's purple moonlight becomes a clear, slightly brighter blue.
    // Lantern light is warm (red above blue) and is left alone.
    float moonlit = seasons_fog_night() * w.w * smoothstep(0.0, 0.06, color.b - color.r);
    graded *= mix(vec3(1.0), vec3(1.05, 1.60, 1.35), moonlit * (1.0 - smoothstep(0.25, 0.6, luma)));
    return mix(color, graded, SEASONS_GRADE);
}

// Tiny glints on snow. They depend on the view direction, so they twinkle as you walk.
vec3 seasons_snow_glint(vec3 albedo, vec3 world, vec3 toCamera, vec3 light, float winter) {
    if (winter <= 0.0 || min(albedo.r, min(albedo.g, albedo.b)) < 0.88) return vec3(0.0);
    float dist = length(toCamera);
    ivec2 cell = ivec2(floor(world.xz * 16.0));
    float seed = seasons_hash(cell) * 40.0 + seasons_hash(cell.yx + 311) * 40.0;
    float turn = dot(toCamera / max(dist, 0.001), vec3(9.0, 5.0, 7.0));
    float flash = pow(max(sin(seed + turn * 3.0), 0.0), 60.0) * step(0.90, seasons_hash(cell + 97));
    return light * vec3(0.55, 0.75, 1.0) * flash * (1.0 - smoothstep(10.0, 36.0, dist)) * winter * SEASONS_SNOW_GLINT;
}
