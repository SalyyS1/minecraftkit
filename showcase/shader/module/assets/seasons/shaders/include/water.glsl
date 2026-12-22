#version 330
// Season Shaders: waves (vertex shader) and water surface (fragment shader).
// Needs fog.glsl, globals.glsl, seasons:config.glsl, seasons:signal.glsl and seasons:sky.glsl first.

// One wave train: returns (height, slope x, slope z). n = whole waves per 1024 blocks.
vec3 seasons_swell(vec2 p, vec2 n, float cycles, float height) {
    float a = SEASONS_TAU * (dot(p, n) / 1024.0 - fract(cycles * GameTime));
    return vec3(sin(a), cos(a) * n * (SEASONS_TAU / 1024.0)) * height;
}

vec3 seasons_waves(vec2 p) {
    return (seasons_swell(p, vec2(97.0, 41.0), 330.0, 0.020)
          + seasons_swell(p, vec2(-63.0, 118.0), 410.0, 0.015)
          + seasons_swell(p, vec2(171.0, -139.0), 620.0, 0.008)) * SEASONS_WAVES;
}

// Fine ripples that only bend the light; they are too small for vertices.
vec3 seasons_ripples(vec2 p) {
    return seasons_swell(p, vec2(311.0, 173.0), 700.0, 0.010)
         + seasons_swell(p, vec2(-229.0, 401.0), 840.0, 0.008)
         + seasons_swell(p, vec2(523.0, -367.0), 1130.0, 0.005);
}

// Thin moving lines of light, like the bottom of a shallow pool.
float seasons_light_lines(vec2 p) {
    float a = seasons_swell(p, vec2(131.0, 67.0), 260.0, 1.0).x;
    float b = seasons_swell(p, vec2(-83.0, 149.0), 310.0, 1.0).x;
    float u = sin(SEASONS_TAU * (dot(p, vec2(229.0, 113.0)) / 1024.0 + 0.27 * b + fract(170.0 * GameTime)));
    float v = sin(SEASONS_TAU * (dot(p, vec2(-127.0, 251.0)) / 1024.0 + 0.27 * a - fract(210.0 * GameTime)));
    float line = 1.0 - min(abs(u), abs(v));
    return pow(max(line, 0.0), 9.0);
}

// world: position modulo 1024, toCamera: camera relative position, light: lightmap colour.
vec4 seasons_water(vec4 vanilla, vec3 world, vec3 toCamera, vec3 light, bool top, vec4 w) {
    vec3 body = seasons_pick(w, vanilla.rgb / max(light, vec3(0.02)),
        vec3(0.20, 0.56, 0.66), vec3(0.04, 0.60, 0.62), vec3(0.15, 0.37, 0.43), vec3(0.17, 0.36, 0.56));
    if (!top) return vec4(body * light, vanilla.a);

    vec2 p = (floor(world.xz * 16.0) + 0.5) / 16.0;     // stay on the 16x pixel grid
    float dist = length(toCamera);
    float near = 1.0 - smoothstep(24.0, 80.0, dist);    // fine detail would flicker far away
    vec3 swell = seasons_waves(p);
    vec3 ripple = seasons_ripples(p) * near;
    vec3 normal = normalize(vec3(-swell.y - ripple.y, 1.0, -swell.z - ripple.z));
    vec3 eye = -toCamera / max(dist, 0.001);
    float facing = clamp(abs(dot(normal, eye)), 0.0, 1.0);
    float mirror = pow(max(1.0 - facing, 0.0), 3.0);

    float crest = clamp(0.5 + (swell.x + ripple.x) * 14.0, 0.0, 1.0);
    vec3 color = body * mix(0.78, 1.18, crest) * light;
    color += light * mix(body, vec3(1.0), 0.6) * seasons_light_lines(p) * 0.30 * near * SEASONS_WATER_LIGHT;

    // The horizon colour is the only sky a terrain shader can see, so that is what we mirror.
    vec3 sky = mix(FogColor.rgb, body * light, 0.18);
    color = mix(color, sky, mirror * 0.72);
    float aurora = w.w * seasons_fog_night() * (1.0 - seasons_rain()) * SEASONS_SKY;
    if (aurora > 0.0) {                                 // the aurora is a function, so it can be mirrored for real
        vec3 bounce = reflect(-eye, normalize(normal * vec3(0.5, 1.0, 0.5)));
        color = mix(color, body * light * 0.55, 0.5 * aurora) + seasons_aurora(bounce) * aurora * mix(0.35, 0.95, mirror);
    }
    float glint = smoothstep(0.62, 0.95, crest) * smoothstep(0.30, 0.85, mirror);
    color += FogColor.rgb * glint * 0.35 * SEASONS_WATER_LIGHT;
    return vec4(color, mix(0.68, 0.94, mirror));
}
