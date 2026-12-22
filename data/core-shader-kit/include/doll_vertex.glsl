#version 330
// Core Shader Kit, wardrobe: the figure in a menu stands where its glyph is placed.
void mck_doll_vertex() {
#ifndef MCK_INTENSITY
    vec2 corner = vec2(mck_corner >= 2 ? 1.0 : 0.0, mck_corner == 1 || mck_corner == 2 ? 1.0 : 0.0);
    mck_c = vec4(vec2(mck_at) - corner * vec2(255.0, 239.0) - vec2(0.0, corner.y * 2.0 - 1.0), 256.0, 240.0);
    mck_tint = vec4(1.0, 1.0, 1.0, Color.a);
    if (mck_origin.x < 0.0) { mck_size.x += mck_origin.x; mck_origin.x = 0.0; }        // narrow window: stay in the visible part
    if (mck_gui) mck_pos.xy = mck_origin + corner * mck_size;
#endif
}
