#version 330
// Season Shaders: wind for plants and leaves (vertex shader).
// Needs globals.glsl, chunksection.glsl, seasons:config.glsl and seasons:signal.glsl first.

// Block position that stays precise far from spawn. It repeats every 1024 blocks,
// and every wave below fits a whole number of times into 1024, so there is no seam.
vec3 seasons_world(vec3 position) {
    return vec3(ChunkPosition & 1023) + position;
}

// waves: whole waves per 1024 blocks on x, y, z. cycles: whole cycles per GameTime
// loop (GameTime runs 0..1 in 24000 ticks = 20 minutes), so the loop point is invisible.
float seasons_wave(vec3 world, vec3 waves, float cycles) {
    return sin(SEASONS_TAU * (dot(world, waves) / 1024.0 - fract(cycles * GameTime)));
}

// The bend of a one block tall plant: slow gusts that travel over the field,
// plus a quick flutter that differs from plant to plant.
vec3 seasons_wind(vec3 world) {
    float gust = 0.5 + 0.33 * seasons_wave(world, vec3(21.0, 0.0, 12.0), 220.0)
                     + 0.17 * seasons_wave(world, vec3(-9.0, 0.0, 40.0), 370.0);
    float flutter = seasons_wave(world, vec3(171.0, 60.0, 133.0), 1050.0);
    vec2 lean = vec2(0.86, 0.51) * (0.05 + 0.26 * gust * gust)
              + vec2(-0.51, 0.86) * flutter * (0.02 + 0.05 * gust);
    lean *= SEASONS_WIND * (1.0 + 0.6 * seasons_rain());
    return vec3(lean.x, -0.6 * dot(lean, lean), lean.y);   // bending also lowers the tip
}

// The pack's plant models move their UVs a fraction of a texel inwards. That is
// invisible, but the vertex shader can read it back and learn two things:
//   u fraction 1/4: plant,  v fraction 1/8, 1/4, 3/8: height 0, 1, 2 blocks above the root
//   u fraction 3/8: leaves, v fraction 1/8
// Returns the height, 3.0 for leaves, or -1.0 for every other block.
float seasons_plant(vec2 uv) {
    vec2 texel = uv * vec2(TextureSize);
    vec2 inset = abs(texel - round(texel)) * 8.0;       // 1/8 texel becomes 1.0
    vec2 code = round(inset);
    if (any(greaterThan(abs(inset - code), vec2(0.06)))) return -1.0;
    if (ivec2(code) == ivec2(3, 1)) return 3.0;
    if (code.x == 2.0 && code.y >= 1.0 && code.y <= 3.0) return code.y - 1.0;
    return -1.0;
}

// Offset for one vertex. It only depends on the world position, so vertices that
// touch (two halves of tall grass, neighbouring leaf blocks) never drift apart.
vec3 seasons_sway(vec3 world, float plant) {
    if (plant < 0.0) return vec3(0.0);
    vec3 bend = seasons_wind(world);
    if (plant > 2.5) {
        float lift = seasons_wave(world, vec3(120.0, 90.0, -140.0), 640.0);
        return vec3(bend.x * 0.4, lift * 0.025 * SEASONS_WIND, bend.z * 0.4);
    }
    return bend * plant * (0.65 + 0.35 * plant);        // roots stay put, tips move most
}
