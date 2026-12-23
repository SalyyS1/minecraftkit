#version 330
#extension GL_ARB_separate_shader_objects : require
// Core Shader Kit, screen effect cold: frost feathers grow in from the corners and bend the picture behind them, the light turns blue, breath hangs in the air.
#include <mck:screen_drawn.glsl>

void main() {
    mck_begin();
    float show = mck_show(), on = mck_smooth(show) * Strength;
    // Ice bends light: the drawing itself says where it is, and its steps say which way.
    vec3 ice = mck_drawn(vec3(0.0), 2, Strength, show);
    float thick = max(ice.r, max(ice.g, ice.b));
    vec2 bend = vec2(thick - 0.45, 0.6 - thick) * step(0.02, thick) * 9.0 * mck_unit() / ScreenSize;
    // Between the feathers the window is misted: every art pixel shows a neighbour, the more the nearer the frame.
    vec2 px = mck_local * mck_size, side = min(px, mck_size - px);
    ivec2 cell = ivec2(floor(px));
    float drift = mck_fbm(floor(px / 3.0) * 0.09 + 7.0), edge = min(side.x, side.y * 1.3) + 26.0 * (drift - 0.5);
    float mist = clamp((44.0 * on - edge) / 34.0, 0.0, 1.0);
    mist = floor(mist * 4.0 + mck_weave()) / 4.0;
    bend += (vec2(mck_hash(cell), mck_hash(cell + 57)) - 0.5) * mist * 11.0 * mck_unit() / ScreenSize;
    vec3 color = mck_scene(texCoord + bend);
    float grey = mck_grey(color);
    vec3 cold = mix(vec3(0.05, 0.09, 0.20), vec3(0.90, 0.97, 1.0), smoothstep(0.0, 0.92, grey * 1.06));
    color = mix(color, mix(cold, color * vec3(0.84, 0.97, 1.16), 0.42), 0.80 * on);
    color = mix(color, mix(vec3(0.62, 0.80, 0.95), vec3(0.92, 0.97, 1.0), grey), mist * 0.34);
    // Breath: a cloud of a few art pixels that leaves the mouth every four seconds, opens and thins out.
    float t = mck_cycle(300.0), out_ = 1.0 - (1.0 - t) * (1.0 - t);
    vec2 mouth = px - vec2(mck_size.x * 0.5 + 26.0 * out_, mck_size.y * (0.93 - 0.24 * out_));
    float cloud = mck_fbm(floor(px / 2.0) * 0.11 + vec2(-t * 5.0, t * 3.0)) - length(mouth * vec2(0.75, 1.25)) / (22.0 + 74.0 * out_) * 0.62;
    float puff = floor(clamp((cloud - 0.05) * 5.0 * (1.0 - t) * smoothstep(0.0, 0.08, t), 0.0, 1.0) * 3.0 + mck_weave() * 0.9) / 3.0;
    color = mix(color, vec3(0.93, 0.97, 1.0), 0.42 * puff * on);
    fragColor = vec4(mck_drawn(color, 2, Strength, show), 1.0);
}
