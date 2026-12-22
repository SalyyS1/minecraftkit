#version 330
// Season Shaders: reads the season out of the fog distances.
//
// The server sets minecraft:visual/fog_end_distance (dimension type or biome).
// The client turns it into the Fog uniform block and adds rain on top:
//     start = S - 160 * rain        end = E - 256 * rain
// 8 * start - 5 * end cancels the rain, so the season survives any weather.
// Under water the client sends the water fog distances instead, so there the
// season is carried by minecraft:visual/water_fog_start_distance.
//
//   season      0 none   1 spring   2 summer   3 autumn   4 winter
//   fog end      1024     1040       1056       1072       1088     (fog start 0)
//   water start  -8.00    -8.25      -8.50      -8.75      -9.00
//
// Needs minecraft:fog.glsl imported first.

const float SEASONS_TAU = 6.28318530718;

bool seasons_under_water() {
    return FogSkyEnd == FogEnvironmentalEnd && FogCloudsEnd == FogEnvironmentalEnd;
}

// 0..4. Fractions appear while the client blends two neighbouring biomes.
float seasons_code() {
    float code = seasons_under_water()
        ? (-8.0 - FogEnvironmentalStart) * 4.0
        : (5.0 * FogEnvironmentalEnd - 8.0 * FogEnvironmentalStart - 5120.0) / 80.0;
    return (code > 0.02 && code < 4.02) ? min(code, 4.0) : 0.0;
}

// How much of spring, summer, autumn, winter. Sums to 1 inside a season.
vec4 seasons_weights() {
    return max(vec4(0.0), 1.0 - abs(vec4(1.0, 2.0, 3.0, 4.0) - seasons_code()));
}

// 0 dry, 1 full rain or snowfall. Only known while a season is set (S is 0).
float seasons_rain() {
    if (seasons_code() == 0.0 || seasons_under_water()) return 0.0;
    return clamp(-FogEnvironmentalStart / 160.0, 0.0, 1.0);
}

// 0 by day, 1 at night. Terrain shaders get no clock, but the fog colour is almost black at night.
float seasons_fog_night() {
    return 1.0 - smoothstep(0.08, 0.40, max(FogColor.g, FogColor.b));
}

vec3 seasons_pick(vec4 w, vec3 none, vec3 spring, vec3 summer, vec3 autumn, vec3 winter) {
    return none * (1.0 - w.x - w.y - w.z - w.w) + spring * w.x + summer * w.y + autumn * w.z + winter * w.w;
}

// Small value noise. mask is the repeat length minus one (a power of two minus one),
// chosen so that noise over seasons_world() has no seam where the position repeats.
float seasons_hash(ivec2 p) {
    uvec2 q = uvec2(p & 1023) * uvec2(1597334677u, 3812015801u);
    uint n = (q.x ^ q.y) * 1597334677u;
    n ^= n >> 15;
    n *= 2246822519u;
    n ^= n >> 13;
    return float(n & 0xffffu) / 65535.0;
}

float seasons_noise(vec2 p, int mask) {
    ivec2 i = ivec2(floor(p));
    ivec2 a = i & mask;
    ivec2 b = (i + 1) & mask;
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(seasons_hash(a), seasons_hash(ivec2(b.x, a.y)), f.x),
               mix(seasons_hash(ivec2(a.x, b.y)), seasons_hash(b), f.x), f.y);
}
