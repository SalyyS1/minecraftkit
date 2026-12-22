#version 330
// Core Shader Kit, minimap and waypoints: where a map tile, a marker or a guide stands. Needs stamps_vertex.glsl.
// The camera position is a uniform of the game, so everything here moves with every frame, not with every server tick.
// The way the player looks is not visible to GUI text. The server sends it as the distance by which it moved the whole line:
//   K = yaw (10 bits, 1024 = one turn) | turn per tick + 64 (7 bits, 2/1024) | game time % 8 (3 bits) | zoom (2 bits) | map turns (1 bit)
// Extra marker pixels, i = 0.. behind the four of every stamped glyph:
//   0 art width - 1, art height - 1, seen in (1 minimap, 2 world map)   1 minimap width, height, blocks per texel
//   2 x   3 z of the tile or place   4 x   5 z of the middle of the map   6 blocks across (2 bytes), 1 = square frame
//   7 pixels to add + 128 (2 bytes), y / 2 + 32   8 number of route points (2 bytes)   9 colour of the route
#ifndef MCK_INTENSITY
ivec3 mck_ext(int i) { return ivec3(round(texelFetch(Sampler0, mck_at + ivec2(mck_step * (4 + i), 0), 0).rgb * 255.0)); }
int mck_int24(ivec3 c) { return (c.r << 16 | c.g << 8 | c.b) - 8388608; }
vec2 mck_from_camera(ivec2 block) { return vec2(block - CameraBlockPos.xz) + CameraOffset.xz; }     // x and z, exact far from 0 0

const int MCK_PIN_STATIC = 1, MCK_PIN_CLAMP = 2, MCK_PIN_TURNS = 4, MCK_PIN_LETTER = 8, MCK_PIN_SELF = 16;

// Colour of a moving target: x and z modulo 4096, 12 bits each. The copy next to the camera is meant.
vec2 mck_sent_target() {
    ivec3 c = ivec3(round(Color.rgb * 255.0));
    ivec2 low = ivec2(c.r << 4 | c.g >> 4, (c.g & 15) << 8 | c.b);
    ivec2 away = ((low - (CameraBlockPos.xz & 4095) + 2048) & 4095) - 2048;
    return vec2(away) + 0.5 + CameraOffset.xz;
}

// A route is a list of points inside its glyph, two pixels each:
//   x + 32768 (2 bytes), y + 128   |   z + 32768 (2 bytes), 0      counted from the place in marker pixels 2, 3 and 7
const float MCK_ROUTE_STEP = 1.0;                                    // blocks between two points

vec4 mck_art_box = vec4(0.0);                                         // the same numbers as mck_c, which is an output

vec3 mck_route_point(int i, vec3 start) {
    int w = max(1, int(mck_art_box.z) / 2);
    ivec2 at = ivec2(mck_art_box.xy) + ivec2(i % w * 2, i / w);
    ivec3 a = ivec3(round(texelFetch(Sampler0, at, 0).rgb * 255.0)), b = ivec3(round(texelFetch(Sampler0, at + ivec2(1, 0), 0).rgb * 255.0));
    return start + vec3(float((a.r << 8 | a.g) - 32768), float(a.b) - 128.0, float((b.r << 8 | b.g) - 32768)) * vec3(0.5);
}

// Dot n of the route ahead of the camera, seen from the camera. The dots stand on a moving grid along the whole route, so none of them
// jumps when the nearest point changes. gap: blocks between dots. level: along the route 0..1, negative = no such dot.
mat2x3 mck_route_pair(int n, float gap, float flow, out float level) {
    int count = min(mck_ext(8).r << 8 | mck_ext(8).g, 1024);
    vec3 start = vec3(mck_from_camera(ivec2(mck_int24(mck_ext(2)), mck_int24(mck_ext(3)))), 0.0).xzy;
    start.y = float(mck_ext(7).b * 2 - 64 - CameraBlockPos.y) + CameraOffset.y;
    int near = 0;
    float best = 1.0e12;
    for (int i = 0; i < count; i++) {
        vec3 p = mck_route_point(i, start) + vec3(0.0, 1.6, 0.0);
        float d = dot(p, p);
        if (d < best) { best = d; near = i; }
    }
    float each = gap / MCK_ROUTE_STEP;
    float t = (ceil((float(near) + 1.0) / each - flow) + float(n) + flow) * each;
    level = t > float(count - 1) ? -1.0 : t / float(count);
    int i = clamp(int(floor(t)), 0, count - 2);
    vec3 a = mck_route_point(i, start), b = mck_route_point(i + 1, start);
    return mat2x3(mix(a, b, clamp(t - float(i), 0.0, 1.0)), b - a);
}
vec3 mck_route_dot(int n, float gap, float flow, out float level) { return mck_route_pair(n, gap, flow, level)[0]; }
#endif
