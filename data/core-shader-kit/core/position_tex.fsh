#version 330
// Core Shader Kit, sky_moods: sun and moon, the only things 1.21.11 draws with this file. A mood paints its own sky.
#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:dynamictransforms.glsl>

uniform sampler2D Sampler0;

in vec2 mck_uv;

out vec4 fragColor;

void main() {
    vec4 color = texture(Sampler0, mck_uv) * ColorModulator;
    if (color.a == 0.0 || mck_mood_code() > 0.5) discard;
    fragColor = color;
}
