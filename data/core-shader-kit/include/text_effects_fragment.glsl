#version 330
// Core Shader Kit, text_effects: letters that change colour.
vec4 mck_text_effects_color() {
    vec4 color = mck_glyph(mck_uv) * mck_color;
    int effect = mck_fx.x;
    if (effect == 0) return color;
    bool shadow = mck_place.y == 0;                        // palette entry 0 is the shadow colour
    vec2 at = mck_place.x == 1 ? mck_plane : vec2(mck_plane.x + mck_plane.y, 0.0) * 40.0;
    if (effect == 6) {                                     // glitch: colour fringes during the burst
        float phase = mck_cycle(400.0);
        if (phase < 0.14 && !shadow) {
            vec2 d = vec2(1.0 / 256.0, 0.0);
            vec4 l = mck_glyph(mck_uv - d), r = mck_glyph(mck_uv + d), m = mck_glyph(mck_uv);
            color = vec4(vec3(l.r * l.a, m.g * m.a, r.b * r.a) * mix(vec3(1.0), mck_color.rgb, 0.4), max(m.a, max(l.a, r.a)) * mck_color.a);
        }
    } else if (effect == 7) {                              // type: appears when the text's opacity passes its step
        color.a = mck_raw.a * 17.0 >= float(mck_fx.y) + 1.0 ? color.a / max(mck_raw.a, 0.01) : 0.0;
    } else if (effect == 10) {                             // outline
        vec2 d = vec2(1.0 / 256.0);
        float near = 0.0;
        for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) near = max(near, mck_glyph(mck_uv + vec2(x, y) * d).a);
        if (shadow) return vec4(0.0);
        if (color.a < 0.1) color = vec4(MCK_PALETTE[0], near * mck_color.a);
    }
    if (shadow) return color;
    if (effect == 3) {                                     // rainbow
        color.rgb *= mck_soft_hue(at.x / 150.0 - mck_cycle(300.0)) / max(mck_color.rgb, 0.05) * max(mck_color.r, max(mck_color.g, mck_color.b));
    } else if (effect == 4) {                              // shine: a light band crosses every 170 pixels
        float band = fract((at.x + at.y * 0.8) / 170.0 - mck_cycle(420.0));
        color.rgb = mix(color.rgb, vec3(1.0), 0.85 * (1.0 - smoothstep(0.0, 0.075, abs(band - 0.5))));
    } else if (effect == 5) {                              // pulse
        color.rgb *= 0.80 + 0.30 * mck_wave(900.0, 0.0);
    } else if (effect == 9) {                              // gradient: tint at the top, second palette colour below
        color.rgb = color.rgb / max(mck_color.rgb, 0.01) * mix(mck_color.rgb, MCK_PALETTE[min(mck_fx.y, MCK_PALETTE_SIZE - 1)], smoothstep(0.1, 0.8, mck_local.y));
    } else if (effect == 11) {                             // fire
        float heat = mck_fbm(vec2(floor(at.x) * 0.22, floor(at.y) * 0.22 + mck_cycle(20.0) * 360.0)) + 0.55 - 0.9 * (1.0 - mck_local.y);
        color.rgb *= 0.0;
        color.rgb = mix(vec3(0.72, 0.13, 0.05), vec3(0.98, 0.50, 0.10), smoothstep(0.05, 0.45, heat));
        color.rgb = mix(color.rgb, vec3(1.0, 0.92, 0.55), smoothstep(0.5, 0.95, heat));
    } else if (effect == 12) {                             // frost
        color.rgb = mix(vec3(0.95, 0.99, 1.0), vec3(0.45, 0.72, 0.95), smoothstep(0.0, 0.85, mck_local.y));
        ivec2 cell = ivec2(floor(at));
        color.rgb += 0.35 * step(0.93, mck_hash(cell)) * max(0.0, mck_wave(600.0, mck_hash(cell + 7)));
    } else if (effect == 13) {                             // neon: hums, with a rare dip
        float dip = step(0.965, mck_noise(vec2(mck_cycle(10.0) * 480.0, 3.0)));
        color.rgb *= 1.06 + 0.05 * mck_wave(3600.0, at.x / 90.0) - 0.45 * dip;
    }
    return color;
}
