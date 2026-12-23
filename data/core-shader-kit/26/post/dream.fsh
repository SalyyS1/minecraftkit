#version 330
#extension GL_ARB_separate_shader_objects : require
// Core Shader Kit, screen effect dream: far things melt into milk, bright ones bloom, everything breathes slowly. For memories, visions and sleep.
#include <mck:screen_effect.glsl>

void main() {
    mck_begin();
    float on = mck_smooth(mck_show()) * Strength;
    vec2 from = texCoord - 0.5, breathe = from * 0.012 * mck_wave(180.0, 0.0) + vec2(sin(texCoord.y * 9.0 + MCK_TAU * mck_cycle(150.0)), cos(texCoord.x * 7.0 + MCK_TAU * mck_cycle(120.0))) * 0.0028;
    vec2 at = texCoord + breathe * on;
    float rim = smoothstep(0.30, 0.78, length(from * vec2(1.15, 1.0)));
    vec3 color = mck_scene(at), glow = vec3(0.0);
    float sum = 0.0;
    for (int ring = 1; ring <= 3; ring++) for (int i = 0; i < 8; i++) {
        float a = (float(i) + 0.5 * float(ring & 1)) / 8.0 * MCK_TAU, r = float(ring) * (2.2 + 4.5 * rim) * mck_unit(), w = 1.0 / float(ring);
        vec3 c = mck_scene(at + vec2(cos(a), sin(a)) * r / ScreenSize);
        glow += c * w; sum += w;
    }
    glow /= sum;
    vec3 soft = mix(color, glow, 0.28 + 0.66 * rim);
    soft += max(glow - 0.52, 0.0) * 0.55;                                                 // the bloom of lamps and sky
    float grey = mck_grey(soft);
    vec3 milk = mix(Tint.rgb * vec3(0.42, 0.36, 0.62), mix(Tint.rgb, vec3(1.0, 0.98, 0.94), 0.72), smoothstep(0.0, 0.95, grey));
    soft = mix(soft, milk, 0.40);
    soft = mix(soft, mix(Tint.rgb, vec3(1.0), 0.45), clamp((mck_blocks(at) - 16.0) / 70.0, 0.0, 1.0) * 0.62);
    soft = mix(soft, mix(Tint.rgb, vec3(1.0), 0.70), floor(clamp(rim * 1.35 - 0.55, 0.0, 1.0) * 4.0 + mck_weave()) / 4.0 * 0.55);
    fragColor = vec4(mix(color, soft, on), 1.0);
}
