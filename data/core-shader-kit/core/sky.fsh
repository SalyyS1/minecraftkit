#version 330
// Core Shader Kit: the sky disc. Features may repaint it.
#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <minecraft:globals.glsl>
#moj_import <mck:base.glsl>
#moj_import <mck:sky_hooks_fragment.glsl>

in vec3 mck_direction;

out vec4 fragColor;

void main() {
    vec4 color = apply_fog(ColorModulator, fog_spherical_distance(mck_direction), fog_cylindrical_distance(mck_direction),
        0.0, FogSkyEnd, FogSkyEnd, FogSkyEnd, FogColor);
    fragColor = vec4(mck_sky_color(color.rgb, normalize(mck_direction)), color.a);
}
