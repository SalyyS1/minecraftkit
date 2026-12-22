#version 330
// Core Shader Kit, wardrobe: a turning figure of the player's build, drawn from boxes. Style: part (0 to 3, 4 = bare figure) + 8 * view.
vec4 mck_ward_fetch(ivec2 p) { return texelFetch(Sampler0, ivec2(round(mck_c.xy)) + p, 0); }
#moj_import <mck:wardrobe.glsl>

// Nearest visible pixel of one box. from, dir: ray in model pixels, y up, front = +z. grow: how far the box is inflated.
void mck_doll_box(vec3 from, vec3 dir, vec3 middle, float swing, vec3 box, float grow, int part, int cube, bool mirror, ivec3 code, inout float best, inout vec4 color) {
    vec3 hang = vec3(0.0, box.y * 0.5 - 1.0, 0.0);                         // arms turn around the shoulder
    mat2 turn = mck_turn(swing);
    vec3 o = from - middle - hang, d = dir;
    o.xy = turn * o.xy; d.xy = turn * d.xy;
    o += hang;
    if (mirror) { o.x = -o.x; d.x = -d.x; }
    d += vec3(lessThan(abs(d), vec3(1.0e-5))) * 1.0e-5;
    vec3 half_ = box * 0.5 + grow, a = (-half_ - o) / d, b = (half_ - o) / d, low = min(a, b), high = max(a, b);
    float t = max(low.x, max(low.y, low.z));
    if (t > min(high.x, min(high.y, high.z)) || t >= best) return;
    vec3 p = clamp((o + d * t) * box / (box + 2.0 * grow) + box * 0.5, vec3(0.0), box - 0.001);        // 0..size, y up
    vec2 at;
    float light;
    if (t == low.y) { at = d.y < 0.0 ? vec2(box.z + p.x, p.z) : vec2(box.z + box.x + p.x, p.z); light = d.y < 0.0 ? 1.06 : 0.60; }
    else if (t == low.z) { at = vec2(d.z < 0.0 ? box.z + p.x : 2.0 * box.z + 2.0 * box.x - 0.001 - p.x, box.z + box.y - 0.001 - p.y); light = 1.0; }
    else {
        bool lit = (d.x > 0.0) != mirror;
        at = vec2(d.x > 0.0 ? p.z : 2.0 * box.z + box.x - 0.001 - p.z, box.z + box.y - 0.001 - p.y);
        light = lit ? 0.90 : 0.74;
    }
    vec4 c = mck_ward_color(part, cube, ivec2(floor(at)), code);
    if (c.a < 0.5) return;
    best = t;
    color = vec4(mix(vec3(0.23, 0.16, 0.36), c.rgb, min(light, 1.0)) * max(light, 1.0) , 1.0);
}

vec4 mck_doll_color() {
    int part = mck_fx.w & 7, view = mck_fx.w >> 3;
    float unit = mck_size.y / 40.0;                                       // GUI pixels per model pixel
    vec2 p = ((mck_local - 0.5) * mck_size) / unit;
    float yaw = view == 2 ? mck_cycle(150.0) * MCK_TAU : (view == 1 ? 3.6 : 0.42) + 0.30 * mck_wave(130.0, 0.0);
    float pitch = 0.20;
    vec3 from = vec3(p.x, -p.y * cos(pitch) + 60.0 * sin(pitch), p.y * sin(pitch) + 60.0 * cos(pitch)), dir = vec3(0.0, -sin(pitch), -cos(pitch));
    from.xz = mck_turn(yaw) * from.xz;
    dir.xz = mck_turn(yaw) * dir.xz;
    from.y += 17.0;
    ivec3 code = ivec3(round(mck_raw.rgb * 255.0));
    float best = 1.0e6, swing = 0.055 + 0.030 * mck_wave(330.0, 0.0);
    vec4 color = vec4(0.0);
    bool bare = part == 4;
    if (part == 0 || bare) {
        if (!bare) mck_doll_box(from, dir, vec3(0.0, 28.0, 0.0), 0.0, vec3(8.0), 0.75, 0, 1, false, code, best, color);
        mck_doll_box(from, dir, vec3(0.0, 28.0, 0.0), 0.0, vec3(8.0), bare ? 0.0 : 0.12, 0, 0, false, bare ? ivec3(240, 0, 0) : code, best, color);
    }
    if (part == 1 || bare) {
        float g = bare ? 0.0 : 0.28;
        ivec3 c = bare ? ivec3(240, 0, 0) : code;
        mck_doll_box(from, dir, vec3(0.0, 18.0, 0.0), 0.0, vec3(8.0, 12.0, 4.0), g, 1, 2, false, c, best, color);
        mck_doll_box(from, dir, vec3(-6.0, 18.0, 0.0), swing, vec3(4.0, 12.0, 4.0), g, 1, 3, false, c, best, color);
        mck_doll_box(from, dir, vec3(6.0, 18.0, 0.0), -swing, vec3(4.0, 12.0, 4.0), g, 1, 3, true, c, best, color);
    }
    if (part == 2 || part == 3 || bare) {
        float g = bare ? 0.0 : part == 2 ? 0.14 : 0.40;
        ivec3 c = bare ? ivec3(240, 0, 0) : code;
        int q = bare ? 2 : part;
        if (part == 2) mck_doll_box(from, dir, vec3(0.0, 18.0, 0.0), 0.0, vec3(8.0, 12.0, 4.0), g, 2, 2, false, c, best, color);
        mck_doll_box(from, dir, vec3(-2.0, 6.0, 0.0), 0.0, vec3(4.0, 12.0, 4.0), g, q, 4, false, c, best, color);
        mck_doll_box(from, dir, vec3(2.0, 6.0, 0.0), 0.0, vec3(4.0, 12.0, 4.0), g, q, 4, true, c, best, color);
    }
    return vec4(color.rgb, color.a * mck_color.a);
}
