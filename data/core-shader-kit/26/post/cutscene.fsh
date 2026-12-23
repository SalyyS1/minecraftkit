#version 330
#extension GL_ARB_separate_shader_objects : require
// Core Shader Kit, screen effect cutscene: black bars slide in and the picture between them moves together, so nothing important is cut off. Titles stay free for the story.
#include <mck:screen_effect.glsl>

void main() {
    mck_begin();
    float t = mck_smooth(mck_show()), bar = floor(t * Strength * 0.25 * mck_size.y + 0.5) / mck_size.y;      // whole art pixels, 1 = a quarter of the screen each
    float y = texCoord.y;
    vec2 at = vec2(texCoord.x, mix(y, 0.5 + (y - 0.5) / (1.0 - 0.45 * bar), 1.0));
    vec3 color = mck_scene((at - 0.5) * (1.0 - 0.50 * bar) + 0.5);
    float grey = mck_grey(color);
    vec3 film = mix(vec3(0.05, 0.07, 0.11), vec3(1.0, 0.97, 0.90), smoothstep(0.0, 1.0, grey));
    color = mix(color, mix(film, color, 0.68) * 1.02, 0.55 * t);                          // cool shadows, warm lights
    if (y < bar || y > 1.0 - bar) color = Tint.rgb;
    fragColor = vec4(color, 1.0);
}
