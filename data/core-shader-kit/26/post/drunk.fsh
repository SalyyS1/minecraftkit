#version 330
#extension GL_ARB_separate_shader_objects : require
// Core Shader Kit, screen effect drunk: the picture leans and swims, a second one drifts away from it and comes back, lamps draw long stars.
#include <mck:screen_effect.glsl>

void main() {
    mck_begin();
    float on = mck_smooth(mck_show()) * Strength, wide = ScreenSize.x / ScreenSize.y;
    float lean = (0.060 * mck_wave(130.0, 0.0) + 0.022 * mck_wave(310.0, 0.3)) * on;
    vec2 from = (texCoord - 0.5) * vec2(wide, 1.0);
    from = mck_turn(lean) * from * (1.0 - 0.075 * on);                                    // a little closer, so that no corner is empty
    vec2 at = from / vec2(wide, 1.0) + 0.5;
    at += vec2(sin(at.y * 7.0 + MCK_TAU * mck_cycle(210.0)) * 0.011, sin(at.x * 5.0 + MCK_TAU * mck_cycle(170.0)) * 0.008) * on;
    float apart = (0.022 + 0.020 * mck_wave(100.0, 0.1)) * on;
    vec3 one = mck_scene(at - vec2(apart, apart * 0.25)), two = mck_scene(at + vec2(apart, apart * 0.25));
    vec3 color = mix(max(one, two), (one + two) * 0.5, 0.62);
    vec3 streak = vec3(0.0);
    for (int i = 1; i <= 6; i++) {
        vec2 step_ = vec2(float(i) * 3.0 * mck_unit() / ScreenSize.x, 0.0);
        streak += max(mck_scene(at + step_) - 0.74, 0.0) + max(mck_scene(at - step_) - 0.74, 0.0);
    }
    color += streak * vec3(0.30, 0.24, 0.12);
    color = mix(color, color * vec3(1.10, 1.02, 0.84) + vec3(0.03, 0.015, 0.0), 0.75);
    fragColor = vec4(mix(mck_scene(texCoord), color, min(on * 3.0, 1.0)), 1.0);
}
