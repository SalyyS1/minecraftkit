#version 330
#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <minecraft:globals.glsl>
#moj_import <mck:base.glsl>
#moj_import <mck:item_effects.glsl>

uniform sampler2D Sampler0;
#ifdef DISSOLVE
uniform sampler2D DissolveMaskSampler;
#endif
#ifdef GLINT
uniform sampler2D GlintSampler;
#endif

in vec3 mck_world;
in vec2 mck_uv;
in vec4 mck_front;
#ifdef PER_FACE_LIGHTING
in vec4 mck_back;
#endif
in vec4 mck_light;
in vec4 mck_overlay;
flat in vec3 mck_tint;
flat in ivec4 mck_ward;
in vec2 mck_shade;
#ifdef GLINT
in vec2 mck_glint;
#endif

out vec4 fragColor;

#moj_import <mck:entity_hooks_fragment.glsl>

void main() {
    vec4 texel = mck_ward.a > 0 ? mck_entity_hook_color() : texture(Sampler0, mck_uv);
#ifdef OIT_ADDITIVE
    texel.a = min(texel.a, 0.99);
#endif
#ifdef ALPHA_CUTOUT
    if (texel.a < ALPHA_CUTOUT) discard;
#endif
#ifdef PER_FACE_LIGHTING
    vec4 shade = gl_FrontFacing ? mck_front : mck_back;
#else
    vec4 shade = mck_front;
#endif
#ifdef DISSOLVE
    if (shade.a < texture(DissolveMaskSampler, mck_uv).a) discard;      // the ender dragon falls to pieces, it does not fade
    shade.a = 1.0;
#endif
    if (mck_ward.a > 0) shade = vec4(vec3(gl_FrontFacing ? mck_shade.x : mck_shade.y), 1.0);
    vec4 color = texel * shade * ColorModulator;
    color.rgb = mix(mck_overlay.rgb, color.rgb, mck_overlay.a);          // red flash when hurt
    color *= mck_light;
    // Armour only. Vanilla banners and horse markings also use these alpha values.
#if defined(ALPHA_CUTOUT) && !defined(EMISSIVE) && !defined(APPLY_TEXTURE_MATRIX) && !defined(OIT_ALPHA_ONLY) && (defined(NO_OVERLAY) || !defined(PER_FACE_LIGHTING))
    vec2 at = mck_uv * vec2(textureSize(Sampler0, 0));
    vec4 exact = texelFetch(Sampler0, ivec2(at), 0);
    int code = int(round(exact.a * 255.0));
    if (mck_ward.a == 0 && code >= 245 && code <= 253) {
        color = mck_item_effect(code, exact, color, mck_tint, mck_light.rgb * 0.85, at);
        color.rgb = mix(mck_overlay.rgb, color.rgb, mck_overlay.a);
        if (color.a < 0.1) discard;
    }
#endif
#ifdef GLINT
    vec3 sheen = GlintAlpha * texture(GlintSampler, mck_glint).rgb;      // the enchantment glint is part of this program now
    color = vec4(color.rgb + sheen * sheen, max(color.a, GlintAlpha));
#endif
    fragColor = apply_fog(color, fog_spherical_distance(mck_world), fog_cylindrical_distance(mck_world),
        FogEnvironmentalStart, FogEnvironmentalEnd, FogRenderDistanceStart, FogRenderDistanceEnd, FogColor);
}
