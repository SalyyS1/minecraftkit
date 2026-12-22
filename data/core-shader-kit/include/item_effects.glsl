#version 330
// Core Shader Kit, item_effects: per-pixel effects on item and armour textures.
// A texture pixel chooses its effect with its alpha value (245 to 253). Needs base.glsl first.
// lit: the ordinary result. tint: the raw tint colour. shade: light without the tint. at: pixel position in the texture.
vec4 mck_item_effect(int alpha, vec4 texel, vec4 lit, vec3 tint, vec3 shade, vec2 at) {
    if (alpha < 245 || alpha > 253) return lit;
    vec3 base = texel.rgb * tint;
    vec2 cell = floor(at);
    float luma = dot(texel.rgb, vec3(0.3, 0.59, 0.11));
    if (alpha == 253) return vec4(base, 1.0);                                  // glow: full brightness
    if (alpha == 252) {                                                       // shimmer: a light band
        float band = fract((cell.x + cell.y) / 40.0 - mck_cycle(420.0));
        return vec4(mix(lit.rgb, vec3(1.0), 0.75 * step(abs(band - 0.5), 0.055)), 1.0);
    }
    if (alpha == 251) {                                                       // energy: bright veins run up the texture
        float n = mck_noise(vec2(cell.x * 0.45, cell.y * 0.30 + mck_cycle(12.0) * 512.0));
        float vein = 1.0 - abs(n - 0.5) * 2.0;
        return vec4(base * mix(0.55, 1.15, vein) + 0.55 * tint * step(0.88, vein), 1.0);
    }
    if (alpha == 250) {                                                       // hologram: see-through with scan lines
        vec3 beam = min(tint.r, min(tint.g, tint.b)) > 0.98 ? vec3(0.50, 0.90, 1.0) : tint;   // no tint: cyan
        float line = 1.0 - 0.13 * step(0.5, fract(cell.y * 0.25));                              // two rows light, two rows darker
        float scan = (1.0 - smoothstep(0.0, 0.08, abs(fract(cell.y / 48.0 + mck_cycle(300.0)) - 0.5)));
        vec3 light = beam * (0.22 + 0.95 * luma) + mix(vec3(1.0), beam, 0.3) * smoothstep(0.72, 1.0, luma) * 0.45;
        return vec4(light * line + beam * scan * 0.30, 0.74 + 0.18 * luma);
    }
    if (alpha == 249) return vec4(mix(vec3(luma), vec3(1.0), 0.15) * mck_soft_hue((cell.x + cell.y) / 42.0 - mck_cycle(300.0)) * 1.15, 1.0);   // rainbow
    if (alpha == 248) {                                                       // dissolve: tint red = progress, green and blue = edge colour mix
        float n = mck_hash(ivec2(cell)) * 0.45 + mck_noise(cell * 0.28) * 0.55;
        float left = n - tint.r * 1.06 + 0.03;
        if (tint.r > 0.004 && left < 0.0) return vec4(0.0);
        if (tint.r > 0.004 && left < 0.13) return vec4(mix(vec3(1.0, 0.95, 0.75), vec3(1.0, tint.g, tint.b), step(0.05, left)), 1.0);
        return vec4(texel.rgb * shade, 1.0);
    }
    if (alpha == 247) return vec4(base * (0.72 + 0.42 * mck_wave(700.0, 0.0)), 1.0);   // pulse: slow glow
    if (alpha == 246) {                                                       // flame
        float n = mck_fbm(vec2(cell.x * 0.35, cell.y * 0.30 + mck_cycle(12.0) * 700.0));
        float h = luma * 0.65 + n * 0.75 - 0.35;
        if (h < 0.05) return vec4(0.0);
        return vec4(mix(mix(tint * 0.75, tint, step(0.25, h)), mix(tint, vec3(1.0, 0.98, 0.85), 0.75), step(0.55, h)), 1.0);
    }
    // 245, stars: a window into a night sky that does not move with the item
    vec2 sky = gl_FragCoord.xy / 3.0;
    float star = 0.0; vec3 color = tint * 0.10 + vec3(0.01, 0.01, 0.03);
    for (int i = 1; i <= 3; i++) {
        vec2 q = floor((sky + vec2(mck_cycle(4.0) * 1024.0 * float(i), 0.0)) / float(i));
        float h = mck_hash(ivec2(q) + i * 191);
        star = max(star, step(0.986, h) * (0.45 + 0.55 * mck_wave(200.0, h * 40.0)) / float(i) * 1.6);
    }
    color += tint * 0.35 * mck_fbm(sky * 0.03);
    return vec4(color + star, 1.0);
}
