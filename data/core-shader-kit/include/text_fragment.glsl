#version 330
// Core Shader Kit: fragment stage of every text shader.
#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <minecraft:globals.glsl>
#moj_import <mck:base.glsl>
#moj_import <mck:palette.glsl>

uniform sampler2D Sampler0;

in vec4 mck_color;
in vec2 mck_uv;
in vec2 mck_local;
in vec2 mck_plane;
in vec3 mck_world;
in vec3 mck_uv_a;
in vec3 mck_uv_b;
flat in vec4 mck_raw;
flat in ivec4 mck_fx;
flat in ivec2 mck_place;
flat in vec2 mck_size;
flat in vec4 mck_a;
flat in vec4 mck_b;
flat in vec4 mck_c;

out vec4 fragColor;

// The two opposite UV corners of this quad. Each corner was sent by one vertex only.
vec4 mck_uv_box() { return vec4(mck_uv_a.xy / max(mck_uv_a.z, 1.0e-5), mck_uv_b.xy / max(mck_uv_b.z, 1.0e-5)); }

// Glyph texture; outside of its own box a glyph is empty, so neighbours in the font atlas never leak in.
vec4 mck_glyph(vec2 uv) {
    vec4 box = mck_uv_box();
    if (any(lessThan(uv, box.xy)) || any(greaterThan(uv, box.zw))) return vec4(0.0);
#ifdef MCK_INTENSITY
    return textureLod(Sampler0, uv, 0.0).rrrr;
#else
    return textureLod(Sampler0, uv, 0.0);
#endif
}

#moj_import <mck:text_features_fragment.glsl>

void main() {
    vec4 color;
    if (mck_fx.z != 0) {
        color = mck_kind_color() * ColorModulator;
        if (color.a < 0.004) discard;
    } else {
        color = mck_text_color() * ColorModulator;
        if (color.a < 0.1) discard;
    }
#ifndef MCK_SEE_THROUGH
    if (mck_fx.z != 6 && mck_fx.z != 11 && mck_fx.z != 12) color = apply_fog(color, fog_spherical_distance(mck_world), fog_cylindrical_distance(mck_world),
        FogEnvironmentalStart, FogEnvironmentalEnd, FogRenderDistanceStart, FogRenderDistanceEnd, FogColor);
#endif
    fragColor = color;
}
