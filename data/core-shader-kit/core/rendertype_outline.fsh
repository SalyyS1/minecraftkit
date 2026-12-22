#version 330
// Core Shader Kit: the silhouette from which the game makes the glowing outline.
#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <minecraft:globals.glsl>
#moj_import <mck:base.glsl>
#moj_import <mck:glow_colors.glsl>

uniform sampler2D Sampler0;

in vec2 mck_uv;
flat in vec3 mck_team;

out vec4 fragColor;

void main() {
    if (texture(Sampler0, mck_uv).a == 0.0) discard;
    fragColor = ColorModulator * vec4(mck_glow_color(mck_team), 1.0);
}
