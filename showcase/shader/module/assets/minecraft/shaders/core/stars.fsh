#version 330
// Season Shaders replacement for the 1.21.11 star fragment shader.
#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:globals.glsl>
#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <seasons:config.glsl>
#moj_import <seasons:signal.glsl>

flat in int seasonsStar;

out vec4 fragColor;

void main() {
    vec4 season = seasons_weights();
    float on = dot(season, vec4(1.0)) * SEASONS_SKY;
    float id = seasons_hash(ivec2(seasonsStar, seasonsStar >> 10));
    float speed = floor(mix(180.0, 520.0, seasons_hash(ivec2(seasonsStar, 77))));
    float twinkle = 0.72 + 0.28 * sin(SEASONS_TAU * (id + fract(speed * GameTime)));
    float bright = mix(0.55, 1.0, id * id) * twinkle * (1.25 + 0.75 * season.w);
    vec3 hue = mix(vec3(0.72, 0.86, 1.0), vec3(1.0, 0.90, 0.78), step(0.72, id));
    fragColor = ColorModulator * mix(vec4(1.0), vec4(hue * bright, 1.0), on);
}
