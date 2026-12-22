#version 330
// Season Shaders replacement for the 1.21.11 terrain fragment shader.
#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:globals.glsl>
#moj_import <minecraft:chunksection.glsl>
#moj_import <seasons:config.glsl>
#moj_import <seasons:signal.glsl>
#moj_import <seasons:sky.glsl>
#moj_import <seasons:water.glsl>
#moj_import <seasons:grade.glsl>

uniform sampler2D Sampler0;

in float sphericalVertexDistance;
in float cylindricalVertexDistance;
in vec4 vertexColor;
in vec2 texCoord0;
in vec3 seasonsWorld;
in vec3 seasonsCamera;
in vec3 seasonsLight;
flat in int seasonsTop;

out vec4 fragColor;

// Crisp pixels with a one-screen-pixel soft edge: snap to the texel, blend only at the seam.
vec4 seasons_texel(vec2 uv, vec2 dx, vec2 dy) {
    vec2 size = vec2(TextureSize);
    vec2 p = uv * size;
    vec2 seam = round(p);
    vec2 width = max((abs(dx) + abs(dy)) * size, vec2(1.0e-4));
    return textureGrad(Sampler0, (seam + clamp((p - seam) / width, -0.5, 0.5)) / size, dx, dy);
}

vec4 seasons_albedo(vec2 uv) {
    vec2 dx = dFdx(uv);
    vec2 dy = dFdy(uv);
    if (UseRgss != 1) return seasons_texel(uv, dx, dy);
    return 0.25 * (seasons_texel(uv + 0.125 * dx + 0.375 * dy, dx * 0.5, dy * 0.5)
                 + seasons_texel(uv - 0.125 * dx - 0.375 * dy, dx * 0.5, dy * 0.5)
                 + seasons_texel(uv + 0.375 * dx - 0.125 * dy, dx * 0.5, dy * 0.5)
                 + seasons_texel(uv - 0.375 * dx + 0.125 * dy, dx * 0.5, dy * 0.5));
}

void main() {
    vec4 albedo = seasons_albedo(texCoord0);
    vec4 color = albedo * vertexColor;
    vec4 season = seasons_weights();
    bool water = false;

#ifdef ALPHA_CUTOUT
    water = ALPHA_CUTOUT < 0.05 && abs(albedo.a * 255.0 - SEASONS_WATER_ALPHA) < 1.5;
#endif
    if (water) {
        color = seasons_water(color, seasonsWorld, seasonsCamera, seasonsLight, seasonsTop == 1, season);
    } else if (season != vec4(0.0)) {
        color.rgb = seasons_grade(color.rgb, season);
        if (seasonsTop == 1) color.rgb += seasons_snow_glint(albedo.rgb, seasonsWorld, seasonsCamera, seasonsLight, season.w);
    }

    color = mix(vec4(FogColor.rgb, FogColor.a * color.a), color, ChunkVisibility);   // chunk fade-in
#ifdef ALPHA_CUTOUT
    if (color.a < ALPHA_CUTOUT) discard;
#endif
    fragColor = apply_fog(color, sphericalVertexDistance, cylindricalVertexDistance,
        FogEnvironmentalStart, FogEnvironmentalEnd, FogRenderDistanceStart, FogRenderDistanceEnd, FogColor);
}
