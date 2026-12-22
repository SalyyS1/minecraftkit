#version 330
// Core Shader Kit, stamped glyphs: pictures that carry their own place and size.
// Four nearly transparent pixels run inwards from every corner of the glyph:
//   0 magic   1 kind, slot, style   2 offset x + 128, y + 128   3 width, height, their high bits
vec4 mck_slot = vec4(0.0);     // for glyph kinds that place themselves
vec2 mck_move = vec2(0.0), mck_origin = vec2(0.0);

void mck_stamps_vertex() {
#ifndef MCK_INTENSITY
    ivec2 at = ivec2(floor(UV0 * vec2(textureSize(Sampler0, 0))));
    ivec4 magic = ivec4(round(texelFetch(Sampler0, at, 0) * 255.0));
    if (magic != ivec4(77, 67, 75, 5)) return;
    int step_ = mck_corner < 2 ? 1 : -1;
    mck_at = at;
    mck_step = step_;
    ivec3 a = ivec3(round(texelFetch(Sampler0, at + ivec2(step_, 0), 0).rgb * 255.0));
    ivec3 b = ivec3(round(texelFetch(Sampler0, at + ivec2(2 * step_, 0), 0).rgb * 255.0));
    ivec3 c = ivec3(round(texelFetch(Sampler0, at + ivec2(3 * step_, 0), 0).rgb * 255.0));
    mck_kind = a.r;
    mck_style = a.b;
    mck_size = vec2(c.r | (c.b >> 4) << 8, c.g | (c.b & 15) << 8);
    vec2 corner = vec2(mck_corner >= 2 ? 1.0 : 0.0, mck_corner == 1 || mck_corner == 2 ? 1.0 : 0.0);
    // Leave out the two marker rows.
    mck_uv_now = (vec2(at) + vec2(corner.x, 1.0 - corner.y)) / vec2(textureSize(Sampler0, 0));
    if (!mck_gui) return;
    if (mck_kind == 4) mck_size = mck_screen;              // overlays always cover the screen
    vec4 slot = MCK_SLOTS[min(a.g, MCK_SLOT_COUNT - 1)];
    vec2 origin = mck_kind == 4 ? vec2(0.0) : floor(slot.xy * mck_screen) + slot.zw + vec2(b.rg) - 128.0 - floor(slot.xy * mck_size);
    mck_slot = slot;
    mck_move = vec2(b.rg) - 128.0;
    mck_origin = origin;
    if (mck_kind < 5) mck_pos.xy = origin + corner * mck_size;
#endif
}
