#version 330
// Core Shader Kit, gauges: bars and radial dials. Colour: red = fill, green = ghost fill, blue unused.
// Glyph art holds two pictures, empty above full.
vec4 mck_gauge_color(bool radial) {
    vec2 p = mck_local;
    vec2 size = max(mck_size, vec2(1.0));
    if (mck_place.x == 0) {                                // in the world the quad keeps the glyph's own shape
        float y = p.y * (2.0 * size.y + 2.0) - 0.5 * size.y - 1.0;
        if (y < 0.0 || y >= size.y) return vec4(0.0);
        p.y = y / size.y;
    }
    float along = radial ? fract(atan(p.x - 0.5, 0.5 - p.y) / MCK_TAU + 1.0) : p.x;
    float fill = mck_raw.r, ghost = max(mck_raw.g, fill);
    if (fill >= 0.998) fill = 1.01;
    vec4 empty = mck_art(p, 0.0, 2.0), full = mck_art(p, 1.0, 2.0);
    vec4 color = empty;
    if (along < fill) {
        color = full.a > 0.04 ? vec4(mix(empty.rgb, full.rgb, full.a), max(empty.a, full.a)) : empty;
        float edge = radial ? (fill - along) * MCK_TAU * length((p - 0.5) * size) : (fill - along) * size.x;
        if (fill < 1.0 && full.a > 0.5) color.rgb += 0.35 * step(edge, 1.0);
        if (full.a > 0.5 && !radial) color.rgb += 0.12 * smoothstep(0.10, 0.0, abs(fract(p.x * 0.5 - mck_cycle(360.0)) - 0.5));
    } else if (along < ghost && full.a > 0.04) {
        color = vec4(mix(empty.rgb, vec3(1.0, 0.93, 0.80), 0.72 * full.a), max(empty.a, full.a));
    }
    if (color.a < 0.04) return vec4(0.0);
    return vec4(color.rgb, color.a * mck_raw.a);
}
