#version 330
#extension GL_ARB_separate_shader_objects : require
// Core Shader Kit, screen effect low_health: the world loses its colours, only red stays; with every heartbeat the picture jumps closer and thorns flinch at the edge.
#include <mck:screen_drawn.glsl>

void main() {
    mck_begin();
    float show = mck_smooth(mck_show()) * Strength, beat = mck_cycle(1080.0);
    float push = beat < 0.10 ? 1.0 - beat * 4.0 : beat > 0.22 && beat < 0.32 ? 0.45 : 0.0;         // two strokes, then rest
    vec2 from = texCoord - 0.5;
    float rim = length(from * vec2(1.25, 1.0)) * 1.55;
    vec2 at = 0.5 + from * (1.0 - 0.022 * push * show);
    vec2 slip = from * rim * rim * (0.010 + 0.014 * push) * show;                       // the edges come apart into two pictures
    vec3 color = vec3(mck_scene(at + slip).r, mck_scene(at).g, mck_scene(at - slip).b);
    float grey = mck_grey(color);
    float red = smoothstep(0.10, 0.34, color.r - max(color.g, color.b) * 1.04);          // what is really red: lava, a cape, the lamps of the enemy
    vec3 pale = mix(vec3(0.05, 0.06, 0.09), vec3(0.86, 0.88, 0.90), smoothstep(0.02, 0.95, grey));
    color = mix(color, mix(pale, color * vec3(1.18, 0.92, 0.88), red), 0.92 * show);
    float dark = clamp((rim - 1.02 + 0.13 * push) * 2.6, 0.0, 1.0) * show;
    color *= 1.0 - 0.72 * floor(dark * 3.0 + mck_weave()) / 3.0;
    fragColor = vec4(mck_drawn(color, 1, 0.62 * Strength, mck_show()), 1.0);
}
