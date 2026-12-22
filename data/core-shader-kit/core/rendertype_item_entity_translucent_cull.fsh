#version 330
#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <minecraft:globals.glsl>
#moj_import <mck:base.glsl>
#moj_import <mck:item_effects.glsl>

uniform sampler2D Sampler0;

in vec3 mck_world;
in vec2 mck_uv;
in vec4 mck_color;
flat in vec3 mck_tint;
in vec3 mck_shade;

out vec4 fragColor;

void main() {
    vec4 texel = texture(Sampler0, mck_uv);
    vec2 at = mck_uv * vec2(textureSize(Sampler0, 0));
    vec4 exact = texelFetch(Sampler0, clamp(ivec2(at), ivec2(0), textureSize(Sampler0, 0) - 1), 0);          // the alpha code must not be blended by mipmaps
    vec4 color = mck_item_effect(int(round(exact.a * 255.0)), exact, texel * mck_color, mck_tint, mck_shade, at) * ColorModulator;
    if (color.a < 0.1) discard;
    fragColor = apply_fog(color, fog_spherical_distance(mck_world), fog_cylindrical_distance(mck_world),
        FogEnvironmentalStart, FogEnvironmentalEnd, FogRenderDistanceStart, FogRenderDistanceEnd, FogColor);
}
