#version 330
// Core Shader Kit: every item of the items atlas (hand, ground, item display, inventory icon).
#moj_import <minecraft:light.glsl>
#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <minecraft:projection.glsl>

in vec3 Position;
in vec4 Color;
in vec2 UV0;
in ivec2 UV2;
in vec3 Normal;

uniform sampler2D Sampler2;

out vec3 mck_world;
out vec2 mck_uv;
out vec4 mck_color;
flat out vec3 mck_tint;
out vec3 mck_shade;

void main() {
    gl_Position = ProjMat * (ModelViewMat * vec4(Position, 1.0));
    mck_world = Position;
    mck_uv = UV0;
    mck_tint = Color.rgb;
    vec4 light = texelFetch(Sampler2, UV2 / 16, 0) * minecraft_mix_light(Light0_Direction, Light1_Direction, Normal, vec4(1.0));
    mck_shade = light.rgb;
    mck_color = light * Color;
}
