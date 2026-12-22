#version 330
// Core Shader Kit, stamped glyphs: helpers for the kinds below.
// Art pixel at p (0..1), without the two marker rows. part / parts picks one of several pictures stacked in the glyph.
vec4 mck_art(vec2 p, float part, float parts) {
    vec4 box = mck_uv_box();
    float texel = 1.0 / float(textureSize(Sampler0, 0).y);
    float top = floor(box.y / texel + 0.3) * texel + texel, bottom = floor(box.w / texel - 0.3) * texel;   // 0.3: corners come back from interpolation, not exact
    vec2 q = clamp(p, 0.0, 0.9999);
    return textureLod(Sampler0, vec2(mix(box.x, box.z, q.x), mix(top, bottom, (part + q.y) / parts)), 0.0);
}
vec4 mck_image_color() {
    vec4 color = textureLod(Sampler0, mck_uv, 0.0);
    return color.a < 0.04 ? vec4(0.0) : color * mck_color;
}
