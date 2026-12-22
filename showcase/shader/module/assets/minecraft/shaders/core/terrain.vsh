#version 330
// Season Shaders replacement for the 1.21.11 terrain vertex shader.
// Inputs, uniforms and the first four outputs are the game's interface; the rest is ours.
#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:globals.glsl>
#moj_import <minecraft:chunksection.glsl>
#moj_import <minecraft:projection.glsl>
#moj_import <seasons:config.glsl>
#moj_import <seasons:signal.glsl>
#moj_import <seasons:wind.glsl>
#moj_import <seasons:sky.glsl>
#moj_import <seasons:water.glsl>
#moj_import <seasons:grade.glsl>

in vec3 Position;
in vec4 Color;
in vec2 UV0;
in ivec2 UV2;
in vec3 Normal;

uniform sampler2D Sampler2;

out float sphericalVertexDistance;
out float cylindricalVertexDistance;
out vec4 vertexColor;
out vec2 texCoord0;
out vec3 seasonsWorld;
out vec3 seasonsCamera;
out vec3 seasonsLight;
flat out int seasonsTop;

void main() {
    vec3 world = seasons_world(Position);
    vec3 pos = Position + vec3(ChunkPosition - CameraBlockPos) + CameraOffset;
    vec4 tint = Color;
    vec4 season = seasons_weights();
    bool leaves = false;

#ifdef ALPHA_CUTOUT
    if (ALPHA_CUTOUT > 0.3) {                            // cutout layer: plants and leaves
        float plant = seasons_plant(UV0);
        leaves = plant > 2.5;
        pos += seasons_sway(world, plant);
    } else if (ALPHA_CUTOUT < 0.05 && abs(fract(Position.y) - 0.8889) < 0.004) {
        pos.y += seasons_waves(world.xz).x - 0.01;       // only open water ends at 8/9 of a block
    }
#endif
    if (season != vec4(0.0) && seasons_is_green(tint.rgb)) {
        tint.rgb = seasons_foliage(tint.rgb, world, Normal, leaves, season);
    }

    gl_Position = ProjMat * ModelViewMat * vec4(pos, 1.0);
    sphericalVertexDistance = fog_spherical_distance(pos);
    cylindricalVertexDistance = fog_cylindrical_distance(pos);
    seasonsLight = texture(Sampler2, clamp(vec2(UV2) / 256.0 + 0.03125, 0.03125, 0.96875)).rgb;
    vertexColor = vec4(tint.rgb * seasonsLight, tint.a);
    texCoord0 = UV0;
    seasonsWorld = world;
    seasonsCamera = pos;
    seasonsTop = Normal.y > 0.5 ? 1 : 0;
}
