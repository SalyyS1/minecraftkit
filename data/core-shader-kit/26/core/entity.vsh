#version 330
// Core Shader Kit, 26.3 and later: mobs, armour, block entities. A program may only name what its variant has.
#if defined(PER_FACE_LIGHTING) || !defined(NO_CARDINAL_LIGHTING)
#moj_import <minecraft:light.glsl>
#endif
#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <minecraft:projection.glsl>
#moj_import <minecraft:sample_lightmap.glsl>

in vec3 Position;
in vec4 Color;
in vec2 UV0;
in ivec2 UV1;
in ivec2 UV2;
in vec3 Normal;

#if !defined(NO_OVERLAY) && !defined(OIT_ALPHA_ONLY)
uniform sampler2D Sampler1;
#endif
#if !defined(EMISSIVE) && !defined(OIT_ALPHA_ONLY)
uniform sampler2D Sampler2;
#endif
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
#ifdef GLINT
out vec2 mck_glint;
#endif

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
#if defined(EMISSIVE) || defined(OIT_ALPHA_ONLY)
    mck_light = vec4(1.0);
#else
    mck_light = sample_lightmap(Sampler2, UV2);
#endif
#if defined(NO_OVERLAY) || defined(OIT_ALPHA_ONLY)
    mck_overlay = vec4(1.0);
#else
    mck_overlay = texelFetch(Sampler1, UV1, 0);
#endif
#ifdef APPLY_TEXTURE_MATRIX
    mck_uv = (TextureMat * vec4(UV0, 0.0, 1.0)).xy;
#else
    mck_uv = UV0;
#endif
#ifdef GLINT
    mck_glint = (TextureMat * vec4(UV0, 0.0, 1.0)).xy;
#endif
}
