#version 330
// Season Shaders: repaints the sky disc. Called by core_shader_kit's sky shader.
#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:globals.glsl>
#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <seasons:config.glsl>
#moj_import <seasons:signal.glsl>
#moj_import <seasons:sky.glsl>

vec3 seasons_repaint(vec3 plain, vec3 dir) {
    vec4 season = seasons_weights();
    if (season == vec4(0.0) || seasons_under_water() || dir.y < 0.0) return plain;
    vec3 color = seasons_sky(ColorModulator.rgb, dir, season);
    // Everything below the disc is cleared to the fog colour, so end exactly there.
    color = mix(FogColor.rgb, color, smoothstep(0.03, mix(0.42, 0.15, seasons_night(ColorModulator.rgb)), dir.y));
    return mix(plain, color, SEASONS_SKY);
}
