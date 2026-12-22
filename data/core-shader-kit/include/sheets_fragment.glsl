#version 330
// Core Shader Kit: drawn sheets. The picture of every effect is pixel art inside its glyph (see scripts/effect_sheets.py);
// the shader only moves it, reveals it and gives it a colour.
// Cell: red = tint step 0..5 or 16 + number of a fixed colour, green = birth (when the shape reaches it), blue = group.
// First row: 16 fixed colours, then 4 pixels per piece: (x, y, w) (h, slot, delay) (offset + 128) (high bits of w), at 80 the own tint, at 81 the count.
ivec4 mck_cell(ivec2 p) {
    ivec2 origin = ivec2(floor(mck_uv_box().xy * vec2(textureSize(Sampler0, 0)) + 0.3)) + ivec2(0, 1);
    return ivec4(round(texelFetch(Sampler0, origin + p, 0) * 255.0));
}
// Six steps around a colour: shadows turn to violet, lights to a warm white.
vec3 mck_ramp(vec3 tint, float s) {
    vec3 deep = vec3(0.13, 0.07, 0.20), light = vec3(1.0, 0.97, 0.90);
    int i = int(clamp(floor(s + 0.5), 0.0, 5.0));
    if (i == 0) return mix(deep, tint, 0.16) * 0.75;
    if (i == 1) return mix(deep, tint, 0.42) * 0.92;
    if (i == 2) return mix(deep, tint, 0.72);
    if (i == 3) return tint;
    return mix(tint, light, i == 4 ? 0.42 : 0.80);
}
vec3 mck_paint(ivec4 cell, vec3 tint, float lift) {
    return cell.r < 16 ? mck_ramp(tint, float(cell.r) + lift) : vec3(mck_cell(ivec2(cell.r - 16, 0)).rgb) / 255.0;
}
vec3 mck_own_tint() { return vec3(mck_cell(ivec2(80, 0)).rgb) / 255.0; }
ivec4 mck_box(int piece) {
    ivec4 a = mck_cell(ivec2(16 + piece * 4, 0));
    return ivec4(a.rg, a.b + 256 * mck_cell(ivec2(19 + piece * 4, 0)).r, mck_cell(ivec2(17 + piece * 4, 0)).r);
}
// Cell of a piece, empty (a = 0) outside of its box.
ivec4 mck_piece(int piece, ivec2 p) {
    ivec4 b = mck_box(piece);
    if (any(lessThan(p, ivec2(0))) || any(greaterThanEqual(p, b.zw))) return ivec4(0);
    return mck_cell(ivec2(b.x + p.x, b.y + p.y + 1));
}
// Animation on twos and threes: a smooth clock becomes n drawings.
float mck_on_steps(float t, float n) { return floor(t * n + 0.001) / n; }
int mck_frame(float per_second) { return int(floor(mck_cycle(10.0) * 120.0 * per_second)); }
