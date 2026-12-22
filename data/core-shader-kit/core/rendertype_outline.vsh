#version 330
#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <minecraft:projection.glsl>

in vec3 Position;
in vec4 Color;
in vec2 UV0;

out vec2 mck_uv;
flat out vec3 mck_team;

void main() {
    mck_uv = UV0;
    mck_team = Color.rgb;
    gl_Position = ProjMat * (ModelViewMat * vec4(Position, 1.0));
}
