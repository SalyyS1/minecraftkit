#version 330
// Season Shaders replacement for the 1.21.11 star vertex shader.
#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <minecraft:projection.glsl>

in vec3 Position;

flat out int seasonsStar;

void main() {
    gl_Position = ProjMat * ModelViewMat * vec4(Position, 1.0);
    seasonsStar = gl_VertexID / 4;  // every star is one quad
}
