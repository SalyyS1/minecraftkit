#version 330
// Core Shader Kit, 26.3 and later: every item (hand, ground, item display, inventory icon), flat ones and those made from blocks.
#moj_import <minecraft:light.glsl>
#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <minecraft:projection.glsl>
#moj_import <minecraft:sample_lightmap.glsl>

in vec3 Position;
in vec4 Color;
in vec2 UV0;
in ivec2 UV1;
in ivec2 UV2;
#ifdef GLINT_SPECIAL
in vec2 UV3;
#endif
in vec3 Normal;

#ifndef OIT_ALPHA_ONLY
uniform sampler2D Sampler1;
uniform sampler2D Sampler2;
#endif

out vec3 mck_world;
out vec2 mck_uv;
out vec4 mck_color;
flat out vec3 mck_tint;
out vec3 mck_shade;
out vec4 mck_flash;         // the red of a hurt mob, already lit
#ifdef GLINT
out vec2 mck_glint;
#endif

void main() {
    gl_Position = ProjMat * (ModelViewMat * vec4(Position, 1.0));
    mck_world = Position;
    mck_uv = UV0;
    mck_tint = Color.rgb;
    vec4 light = minecraft_mix_light(Light0_Direction, Light1_Direction, Normal, vec4(1.0));
    mck_flash = vec4(1.0);
#ifndef OIT_ALPHA_ONLY
    vec4 lamp = sample_lightmap(Sampler2, UV2);
    mck_flash = texelFetch(Sampler1, UV1, 0);
    mck_flash.rgb *= lamp.rgb;
    light *= lamp;
#endif
    mck_shade = light.rgb;
    mck_color = light * Color;
#ifdef GLINT
#ifdef GLINT_SPECIAL
    vec2 sheen = UV3;
#else
    vec2 sheen = UV0;
#endif
    mck_glint = (TextureMat * vec4(sheen, 0.0, 1.0)).xy;
#endif
}
