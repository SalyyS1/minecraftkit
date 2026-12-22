#version 330
#moj_import <mck:mood_colors.glsl>
// Core Shader Kit, sky_moods: skies for arenas and dimensions. Needs base.glsl first.
// Colour for a view direction.
vec3 mck_mood_sky(int mood, vec3 dir) {
    float up = clamp(dir.y, 0.0, 1.0);
    vec2 plane = dir.xz / (dir.y + 0.18);
    vec2 drift = 6.0 * vec2(sin(MCK_TAU * GameTime), cos(MCK_TAU * GameTime));
    if (mood == 1) {                                                   // blood moon
        vec3 moonDir = mck_dir(vec3(0.0, 0.42, -1.0));
        float m = dot(dir, moonDir);
        vec3 color = mix(vec3(0.36, 0.05, 0.07), vec3(0.07, 0.01, 0.04), smoothstep(0.0, 0.7, up));
        float cloud = mck_fbm(plane * 1.7 + drift);
        vec3 right = mck_dir(cross(moonDir, vec3(0.0, 1.0, 0.0)));
        vec2 q = vec2(dot(dir, right), dot(dir, cross(right, moonDir)));
        vec2 grid = floor(q * 110.0);
        float r = length(grid) / 110.0;
        color += vec3(0.75, 0.10, 0.08) * exp(-max(r - 0.12, 0.0) * 7.0) * step(0.0, m) * 0.75;
        if (r < 0.13 && m > 0.0) color = mix(vec3(0.98, 0.42, 0.30), vec3(0.70, 0.13, 0.12), step(0.52, mck_noise(grid * 0.16 + 9.0)));
        return mix(color, vec3(0.16, 0.02, 0.05), 0.75 * smoothstep(0.50, 0.75, cloud));
    }
    if (mood == 2) {                                                   // void: nebula and stars
        vec3 color = mix(vec3(0.07, 0.02, 0.13), vec3(0.01, 0.01, 0.04), up);
        float n = mck_fbm(plane * 1.4 + drift * 0.6), n2 = mck_fbm(plane * 2.6 - drift + 30.0);
        color += vec3(0.42, 0.14, 0.62) * smoothstep(0.42, 0.85, n) + vec3(0.08, 0.32, 0.55) * smoothstep(0.50, 0.9, n2);
        ivec3 cell = ivec3(floor(dir * 150.0));
        float h = mck_hash(cell.xy + cell.z * 811);
        return color + vec3(0.9, 0.9, 1.0) * step(0.9955, h) * (0.55 + 0.45 * mck_wave(240.0, h * 900.0));
    }
    if (mood == 3) {                                                   // storm: low clouds, slow distant light
        float n = mck_fbm(plane * 1.5 + drift * 1.4), n2 = mck_fbm(plane * 3.2 + drift * 2.0 + 12.0);
        vec3 color = mix(vec3(0.17, 0.20, 0.24), vec3(0.42, 0.46, 0.50), n * 0.65 + n2 * 0.35);
        float glow = mck_pow(max(0.0, mck_wave(140.0, 0.0)), 10.0) * smoothstep(0.42, 0.75, mck_fbm(plane * 0.55 + drift)) * (0.25 + 1.1 * n2);
        return color + vec3(0.30, 0.36, 0.52) * glow;
    }
    if (mood == 4) {                                                   // ember: smoke over fire
        float n = mck_fbm(plane * 1.6 + drift * 1.2);
        vec3 color = mix(vec3(0.95, 0.36, 0.08), vec3(0.16, 0.05, 0.05), smoothstep(0.0, 0.45, up));
        color = mix(color, vec3(0.08, 0.05, 0.06), 0.8 * smoothstep(0.42, 0.75, n));
        ivec3 cell = ivec3(floor((dir - vec3(0.0, mck_cycle(4.0) * 8.0, 0.0)) * 95.0));
        return color + vec3(1.0, 0.55, 0.15) * step(0.9975, mck_hash(cell.xy + cell.z * 577)) * (1.0 - smoothstep(0.1, 0.9, up));
    }
    if (mood == 5) {                                                   // aurora
        vec3 color = mix(vec3(0.05, 0.12, 0.20), vec3(0.01, 0.02, 0.07), up);
        for (int i = 0; i < 8; i++) {
            float h = (float(i) + 0.5) / 8.0;
            vec2 q = dir.xz / (dir.y + 0.14) * (1.0 + 0.5 * h);
            float bend = mck_noise(q * 1.2 + drift);
            float d = q.y * 0.7 + 0.6 + (bend - 0.5) * 2.2;
            color += mix(vec3(0.15, 0.95, 0.60), vec3(0.60, 0.35, 0.95), h) * exp(-d * d * 18.0) * (0.35 + 0.9 * mck_noise(vec2(q.x * 10.0 + bend * 8.0, 1.0))) * (1.0 - h) * 0.30 * smoothstep(0.03, 0.2, dir.y);
        }
        return color;
    }
    // golden hour
    float n = mck_fbm(plane * vec2(1.0, 2.4) + drift * 0.8);
    vec3 color = mix(vec3(1.0, 0.70, 0.42), vec3(0.42, 0.45, 0.72), smoothstep(0.0, 0.65, up));
    return mix(color, vec3(1.0, 0.86, 0.72), 0.7 * smoothstep(0.50, 0.72, n));
}

// The whole view: below the horizon the fog colour, above it the painted sky.
vec3 mck_mood_dome(int mood, vec3 dir) {
    return mix(mck_mood_fog(mood), mck_mood_sky(mood, mck_dir(vec3(dir.x, max(dir.y, 0.004), dir.z))), smoothstep(0.0, 0.20, dir.y));
}
