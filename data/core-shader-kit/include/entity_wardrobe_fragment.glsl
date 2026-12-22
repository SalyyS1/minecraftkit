#version 330
// Core Shader Kit, wardrobe: colour of one pixel of the clothes.
vec4 mck_ward_fetch(ivec2 p) { return texelFetch(Sampler0, p, 0); }
#moj_import <mck:wardrobe.glsl>
const float MCK_WARD_OUT[4] = float[4](0.45, 0.55, 0.12, 0.35);
vec4 mck_entity_ward() {
    vec2 px = mck_uv * vec2(64.0, 32.0);
    int part = mck_ward.a - 1, cube = part == 0 ? (px.x < 32.0 ? 0 : 1) : px.x < 16.0 ? 4 : px.x < 40.0 ? 2 : 3;
    vec3 box = cube < 2 ? vec3(8.0) : cube == 2 ? vec3(8.0, 12.0, 4.0) : vec3(4.0, 12.0, 4.0);      // width, height, depth
    vec2 net = cube == 0 ? vec2(0.0) : cube == 1 ? vec2(32.0, 0.0) : cube == 2 ? vec2(16.0) : cube == 3 ? vec2(40.0, 16.0) : vec2(0.0, 16.0);
    float grown = cube == 1 ? 1.5 : part == 2 ? (cube == 4 ? 0.4 : 0.5) : cube == 4 ? 0.9 : 1.0;    // how far the game inflates this box
    vec2 p = px - net, from, size;
    if (p.y < box.z) { size = box.xz; from = vec2(p.x < box.z + box.x ? box.z : box.z + box.x, 0.0); }
    else {
        bool side = p.x < box.z || p.x >= box.z + box.x && p.x < 2.0 * box.z + box.x;
        size = vec2(side ? box.z : box.x, box.y);
        from = vec2(p.x < box.z ? 0.0 : p.x < box.z + box.x ? box.z : p.x < 2.0 * box.z + box.x ? box.z + box.x : 2.0 * box.z + box.x, box.z);
    }
    float left = max(0.0, grown - MCK_WARD_OUT[clamp(part, 0, 3)]);
    vec2 q = p - from - size * 0.5;
    q *= (size + 2.0 * grown) / (size + 2.0 * left);
    if (any(greaterThan(abs(q), size * 0.5))) return vec4(0.0);
    ivec2 at = ivec2(from + clamp(floor(q + size * 0.5), vec2(0.0), size - 1.0));
    return mck_ward_color(part, cube, at, mck_ward.rgb);
}
