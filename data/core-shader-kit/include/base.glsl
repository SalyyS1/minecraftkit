#version 330
// Core Shader Kit: helpers shared by every feature. Needs minecraft:globals.glsl first.
const float MCK_TAU = 6.28318530718;

// 0..1, n whole turns per 20 minutes (GameTime runs 0..1 in 24000 ticks), so nothing jumps when it wraps.
// 1200 turns = one per second.
float mck_cycle(float n) { return fract(n * GameTime); }
float mck_wave(float n, float offset) { return sin(MCK_TAU * (mck_cycle(n) + offset)); }

float mck_hash(ivec2 p) {
    uvec2 q = uvec2(p) * uvec2(1597334677u, 3812015801u);
    uint n = (q.x ^ q.y) * 1597334677u;
    n ^= n >> 15; n *= 2246822519u; n ^= n >> 13;
    return float(n & 0xffffu) / 65535.0;
}
float mck_noise(vec2 p) {
    ivec2 i = ivec2(floor(p));
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(mck_hash(i), mck_hash(i + ivec2(1, 0)), f.x),
               mix(mck_hash(i + ivec2(0, 1)), mck_hash(i + ivec2(1, 1)), f.x), f.y);
}
float mck_fbm(vec2 p) { return mck_noise(p) * 0.55 + mck_noise(p * 2.07 + 17.0) * 0.3 + mck_noise(p * 4.3 + 41.0) * 0.15; }

vec3 mck_hue(float h) { return clamp(abs(fract(h + vec3(0.0, 2.0, 1.0) / 3.0) * 6.0 - 3.0) - 1.0, 0.0, 1.0); }
vec3 mck_soft_hue(float h) { return mix(vec3(1.0), mck_hue(h), 0.72); }

// normalize(), atan() and pow() are undefined for a zero vector or a negative base; drivers answer with NaN, zero or garbage.
vec3 mck_dir(vec3 v) { float n = dot(v, v); return n > 1.0e-20 ? v * inversesqrt(n) : vec3(0.0, 1.0, 0.0); }
float mck_angle(float y, float x) { return abs(x) + abs(y) > 1.0e-9 ? atan(y, x) : 0.0; }
float mck_pow(float base, float power) { return pow(max(base, 1.0e-6), power); }

mat2 mck_turn(float a) { return mat2(cos(a), sin(a), -sin(a), cos(a)); }
