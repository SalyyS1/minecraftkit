#version 330
// Season Shaders: sky dome colours and the winter aurora.
// Needs fog.glsl, globals.glsl, seasons:config.glsl and seasons:signal.glsl first.

// 0 by day, 1 at night. The sky colour uniform is black at night.
float seasons_night(vec3 skyColor) {
    return 1.0 - smoothstep(0.02, 0.22, dot(skyColor, vec3(0.3, 0.5, 0.2)));
}

vec3 seasons_aurora(vec3 dir) {
    if (dir.y < 0.04) return vec3(0.0);
    // Slow sines instead of a plain scroll: they return to the start when GameTime loops.
    vec2 drift = 8.0 * vec2(sin(SEASONS_TAU * GameTime), cos(SEASONS_TAU * GameTime));
    vec3 sum = vec3(0.0);
    const int STEPS = 18;
    for (int i = 0; i < STEPS; i++) {
        float h = (float(i) + 0.5) / float(STEPS);       // height inside the curtain
        vec2 p = dir.xz / (dir.y + 0.12) * (1.0 + 0.55 * h);
        // A folded ribbon: noise bends the band, finer noise draws the vertical rays.
        float bend = seasons_noise(p * 1.3 + drift, 1023);
        float d = p.y * 0.75 + 0.55 + (bend - 0.5) * 2.1 + 0.25 * p.x;
        float d2 = p.y * 0.75 + 2.35 + (bend - 0.5) * 2.6 - 0.2 * p.x;
        float ribbon = exp(-d * d * 30.0) + 0.7 * exp(-d2 * d2 * 16.0);
        float rays = seasons_noise(vec2(p.x * 11.0 + bend * 9.0, drift.x * 5.0), 1023);
        rays = 0.18 + 1.05 * rays * rays;
        vec3 tint = mix(vec3(0.16, 0.95, 0.62), vec3(0.42, 0.55, 1.00), smoothstep(0.05, 0.50, h));
        tint = mix(tint, vec3(0.95, 0.42, 0.72), smoothstep(0.50, 1.0, h));
        sum += tint * ribbon * rays * pow(max(1.0 - h, 0.0), 1.3);
    }
    return sum / float(STEPS) * 3.6 * smoothstep(0.04, 0.22, dir.y);
}

vec3 seasons_sky(vec3 skyColor, vec3 dir, vec4 w) {
    float night = seasons_night(skyColor);
    float up = clamp(dir.y, 0.0, 1.0);
    float clear = 1.0 - seasons_rain();
    // By day: a deeper zenith and a soft coloured band above the horizon.
    vec3 zenith = seasons_pick(w, vec3(1.0), vec3(0.92, 0.98, 1.00), vec3(0.62, 0.92, 1.02), vec3(0.86, 0.90, 0.92), vec3(0.80, 0.93, 1.03));
    vec3 band = seasons_pick(w, vec3(1.0), vec3(1.00, 0.80, 0.86), vec3(0.82, 0.98, 0.94), vec3(1.00, 0.80, 0.56), vec3(0.88, 0.94, 1.00));
    float day = 1.0 - night;
    vec3 color = skyColor * mix(vec3(1.0), zenith, up);
    color = mix(color, band * max(skyColor.b, 0.0), day * clear * 0.55 * (1.0 - smoothstep(0.05, 0.60, up)));
    // By night: not black, but a very dark season blue.
    vec3 dusk = seasons_pick(w, vec3(0.0), vec3(0.055, 0.045, 0.10), vec3(0.020, 0.060, 0.10), vec3(0.060, 0.040, 0.075), vec3(0.045, 0.075, 0.155));
    color += dusk * night * clear * (1.0 - 0.55 * up);
    if (w.w > 0.0 && night > 0.0) color += seasons_aurora(dir) * night * clear * w.w;
    return color;
}
