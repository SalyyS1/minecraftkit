#version 330
#extension GL_ARB_separate_shader_objects : require
// Core Shader Kit, screen effect arena: everything beyond the ring of the fight sinks into the colour of the boss, what is near gets hard light. Embers cross the picture.
#include <mck:screen_effect.glsl>

void main() {
    mck_begin();
    float on = mck_smooth(mck_show()) * Strength, far = mck_blocks(texCoord);
    vec3 color = mck_scene(texCoord), deep = Tint.rgb * 0.16, lit = mix(Tint.rgb, vec3(1.0, 0.93, 0.84), 0.62);
    float grey = mck_grey(color);
    // Near: more contrast, shadows in the colour of the boss.
    vec3 near = mix(deep, lit, smoothstep(0.03, 0.80, grey)) * 0.5 + color * 0.62;
    near = clamp((near - 0.5) * 1.14 + 0.5, 0.0, 1.0);
    // Far: five steps down to a wall of the same colour; the sky glows a little above the horizon.
    float depth = clamp((far - 13.0) / 30.0, 0.0, 1.0);
    depth = floor(depth * 5.0 + mck_weave()) / 5.0;
    vec3 wall = mix(deep * 0.9, Tint.rgb * 0.42, smoothstep(0.35, 0.85, grey) * 0.8);
    vec3 fight = mix(near, wall, depth * 0.94);
    color = mix(color, fight, on);
    vec2 px = floor(mck_local * mck_size);
    for (int i = 0; i < 14; i++) {                                                        // embers rise on typed lanes, behind what is near
        float lane = fract(float(i) * 0.379 + 0.11), go = fract(mck_cycle(100.0 + float(i * i % 7) * 30.0) + float(i) * 0.37);
        vec2 at = floor(vec2((lane + 0.05 * sin(go * 7.0 + float(i))) * mck_size.x, (1.04 - go * 1.1) * mck_size.y));
        vec2 off = px - at;
        float big = float(i % 3 == 0 ? 2 : 1);
        if (off.x >= 0.0 && off.y >= 0.0 && off.x < big && off.y < big && go < 0.94 && far > 2.0) color = mix(color, i % 2 == 0 ? vec3(1.0, 0.86, 0.55) : lit, on);
    }
    fragColor = vec4(color, 1.0);
}
