#ifndef MCK_MCK_SCREEN_EFFECT_GLSL
#define MCK_MCK_SCREEN_EFFECT_GLSL
// Core Shader Kit, screen effects: what all of them share. The picture of the world is finished, the HUD is not drawn yet, so it stays clear.
#include <minecraft:globals.glsl>
#include <mck:base.glsl>
uniform sampler2D InSampler;           // the world
uniform sampler2D DepthSampler;        // how far away it is
uniform sampler2D StartSampler;        // one pixel, see clock.fsh
layout(std140) uniform SamplerInfo { vec2 OutSize; vec2 InSize; };
layout(std140) uniform Effect { vec4 Tint; float Strength; float Seconds; float Way; };
layout(location = 0) in vec2 texCoord;
layout(location = 0) out vec4 fragColor;

float mck_unit() { return max(1.0, floor(min(ScreenSize.x / 427.0, ScreenSize.y / 240.0) + 0.01)); }      // window pixels per art pixel, about the GUI scale
vec2 mck_size = vec2(1.0), mck_local = vec2(0.0);                                                       // the screen in art pixels, place on it, y down

// 0..1: how far the effect has come in, or, on its way out, how much of it is left.
float mck_show() {
    vec4 start = texelFetch(StartSampler, ivec2(0), 0);
    float began = dot(floor(start.rgb * 255.0 + 0.5), vec3(65536.0, 256.0, 1.0)) / 16777216.0;
    float t = start.a > 0.75 ? 1.0 : clamp(fract(GameTime - began) * 1200.0 / max(Seconds, 0.05), 0.0, 1.0);
    return Way < 0.0 ? 1.0 - t : t;
}
float mck_smooth(float t) { return t * t * (3.0 - 2.0 * t); }
vec3 mck_scene(vec2 at) { return textureLod(InSampler, clamp(at, 0.5 / InSize, 1.0 - 0.5 / InSize), 0.0).rgb; }
// Blocks from the eye. Depth is 1 at the eye and 0 at the sky, which answers with a very large number.
float mck_blocks(vec2 at) { return 0.05 / max(textureLod(DepthSampler, at, 0.0).r, 1.0e-6); }
float mck_grey(vec3 c) { return dot(c, vec3(0.30, 0.59, 0.11)); }
// Dither of 4 x 4 art pixels: a soft edge becomes steps of pixels instead of a blur.
float mck_weave() {
    const float WEAVE[16] = float[](0.0, 8.0, 2.0, 10.0, 12.0, 4.0, 14.0, 6.0, 3.0, 11.0, 1.0, 9.0, 15.0, 7.0, 13.0, 5.0);
    ivec2 w = ivec2(floor(mck_local * mck_size)) & 3;
    return (WEAVE[w.y * 4 + w.x] + 0.5) / 16.0;
}

void mck_begin() {
    mck_size = ceil(ScreenSize / mck_unit() - 0.01);
    mck_local = (floor(vec2(texCoord.x, 1.0 - texCoord.y) * ScreenSize / mck_unit()) + 0.5) / mck_size;
}
#endif
