#version 330
#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <minecraft:projection.glsl>
#moj_import <minecraft:globals.glsl>
#moj_import <mck:sky_hooks_vertex.glsl>

in vec3 Position;

out vec3 mck_direction;      // the sky disc is centred on the camera, so its position is the view direction

void main() {
    vec3 at = mck_sky_vertex(Position);
    mck_direction = at;
    gl_Position = ProjMat * (ModelViewMat * vec4(at, 1.0));
}
