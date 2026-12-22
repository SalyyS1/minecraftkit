#version 330
// Core Shader Kit: mobs, armour, block entities and items made from block textures.
#moj_import <minecraft:light.glsl>
#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <minecraft:projection.glsl>

in vec3 Position;
in vec4 Color;
in vec2 UV0;
in ivec2 UV1;
in ivec2 UV2;
in vec3 Normal;

#ifndef NO_OVERLAY
uniform sampler2D Sampler1;
#endif
uniform sampler2D Sampler2;
uniform sampler2D Sampler0;

out vec3 mck_world;
out vec2 mck_uv;
out vec4 mck_front;
#ifdef PER_FACE_LIGHTING
out vec4 mck_back;
#endif
out vec4 mck_light;
out vec4 mck_overlay;
flat out vec3 mck_tint;
flat out ivec4 mck_ward;       // wardrobe: the colour as sent and the part + 1, 0 for everything else
out vec2 mck_shade;           // light on the front and the back of a face, without the tint

vec3 mck_at;
#moj_import <mck:entity_hooks_vertex.glsl>

void main() {
    mck_at = Position;
    mck_ward = ivec4(0);
    mck_shade = vec2(1.0);
    mck_entity_hook();
    gl_Position = ProjMat * (ModelViewMat * vec4(mck_at, 1.0));
    mck_world = mck_at;
    mck_tint = Color.rgb;
#if defined(PER_FACE_LIGHTING)
    vec2 facing = minecraft_compute_light(Light0_Direction, Light1_Direction, Normal);
    mck_front = minecraft_mix_light_separate(facing, Color);
    mck_back = minecraft_mix_light_separate(-facing, Color);
    mck_shade = vec2(minecraft_mix_light_separate(facing, vec4(1.0)).r, minecraft_mix_light_separate(-facing, vec4(1.0)).r);
#elif defined(NO_CARDINAL_LIGHTING)
    mck_front = Color;
#else
    mck_front = minecraft_mix_light(Light0_Direction, Light1_Direction, Normal, Color);
#endif
#ifdef EMISSIVE
    mck_light = vec4(1.0);
#else
    mck_light = texelFetch(Sampler2, UV2 / 16, 0);
#endif
#ifdef NO_OVERLAY
    mck_overlay = vec4(1.0);
#else
    mck_overlay = texelFetch(Sampler1, UV1, 0);
#endif
#ifdef APPLY_TEXTURE_MATRIX
    mck_uv = (TextureMat * vec4(UV0, 0.0, 1.0)).xy;
#else
    mck_uv = UV0;
#endif
}
