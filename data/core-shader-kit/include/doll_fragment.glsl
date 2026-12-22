#version 330
// Core Shader Kit, wardrobe: a turning figure of the player's build, drawn from boxes. Style: part (0 to 3, 4 = bare figure) + 8 * view.
vec4 mck_ward_fetch(ivec2 p) { return texelFetch(Sampler0, ivec2(round(mck_c.xy)) + p, 0); }
#moj_import <mck:wardrobe.glsl>

// Nearest visible pixel of one box. from, dir: ray in model pixels, y up, front = +z. grow: how far the box stands off the body at its upper
// and at its lower edge. reach: a face is never wider than this beyond the body, so a very wide brim has cut corners, as in the world.
void mck_doll_box(vec3 from, vec3 dir, vec3 middle, float swing, vec3 box, vec2 grow, float reach, int part, int cube, bool mirror, ivec3 code, inout float best, inout vec4 color) {
    vec3 hang = vec3(0.0, box.y * 0.5 - 1.0, 0.0);                         // arms turn around the shoulder
    mat2 turn = mck_turn(swing);
    vec3 o = from - middle - hang, d = dir;
    o.xy = turn * o.xy; d.xy = turn * d.xy;
    o += hang;
    if (mirror) { o.x = -o.x; d.x = -d.x; }
    d += vec3(lessThan(abs(d), vec3(1.0e-5))) * 1.0e-5;
    vec3 half_ = box * 0.5;
    float top = half_.y + grow.x, slope = (grow.y - grow.x) / (2.0 * top);
    for (int i = 0; i < 6; i++) {                                         // upper, lower, right, left, back, front
        float s = (i & 1) == 0 ? 1.0 : -1.0, t;
        vec2 cut, at;
        if (i < 2) t = (s * top - o.y) / d.y;
        else if (i < 4) t = (half_.x + grow.x + slope * (top - o.y) - s * o.x) / (s * d.x + slope * d.y);
        else t = (half_.z + grow.x + slope * (top - o.y) - s * o.z) / (s * d.z + slope * d.y);
        // Only faces that look at the viewer: the parts are drawn one over the other, so an inner side would cover what lies in front of it.
        if (t <= 0.0 || t >= best || (i < 2 ? s * d.y : s * (i < 4 ? d.x : d.z) + slope * d.y) > 0.0) continue;
        vec3 p = o + d * t;
        float down = clamp((top - p.y) / (2.0 * top), 0.0, 1.0), wide = mix(grow.x, grow.y, down), open = min(wide, reach);
        if (abs(p.y) > top + 1.0e-3 || i != 2 && i != 3 && abs(p.x) > half_.x + open || i < 4 && abs(p.z) > half_.z + open) continue;
        vec3 m = clamp(vec3(p.x / (half_.x + wide), 0.0, p.z / (half_.z + wide)) * 0.5 + 0.5, vec3(0.0), vec3(0.9999)) * box;
        float row = box.z + min(down, 0.9999) * box.y, light;
        if (i < 2) { at = vec2(box.z + (i == 0 ? 0.0 : box.x) + m.x, m.z); light = i == 0 ? 1.06 : 0.60; }
        else if (i < 4) { at = vec2(i == 3 ? m.z : 2.0 * box.z + box.x - 0.001 - m.z, row); light = (i == 3) != mirror ? 0.90 : 0.74; }
        else { at = vec2(i == 4 ? box.z + m.x : 2.0 * (box.z + box.x) - 0.001 - m.x, row); light = 1.0; }
        vec4 c = mck_ward_color(part, cube, ivec2(floor(at)), code);
        if (c.a < 0.5) continue;
        best = t;
        color = vec4(mix(vec3(0.23, 0.16, 0.36), c.rgb, min(light, 1.0)) * max(light, 1.0), 1.0);
    }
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
        if (!bare) mck_doll_box(from, dir, vec3(0.0, 28.0, 0.0), 0.0, vec3(8.0), mck_ward_room(0, 1, code, 0.75), 1.5, 0, 1, false, code, best, color);
        mck_doll_box(from, dir, vec3(0.0, 28.0, 0.0), 0.0, vec3(8.0), vec2(bare ? 0.0 : 0.12), 1.0, 0, 0, false, bare ? ivec3(240, 0, 0) : code, best, color);
    }
    if (part == 1 || bare) {
        ivec3 c = bare ? ivec3(240, 0, 0) : code;
        vec2 g = bare ? vec2(0.0) : mck_ward_room(1, 2, code, 0.28), arm = bare ? vec2(0.0) : mck_ward_room(1, 3, code, 0.28);
        mck_doll_box(from, dir, vec3(0.0, 18.0, 0.0), 0.0, vec3(8.0, 12.0, 4.0), g, 1.0, 1, 2, false, c, best, color);
        mck_doll_box(from, dir, vec3(-6.0, 18.0, 0.0), swing, vec3(4.0, 12.0, 4.0), arm, 1.0, 1, 3, false, c, best, color);
        mck_doll_box(from, dir, vec3(6.0, 18.0, 0.0), -swing, vec3(4.0, 12.0, 4.0), arm, 1.0, 1, 3, true, c, best, color);
    }
    if (part == 2 || part == 3 || bare) {
        vec2 g = bare ? vec2(0.0) : mck_ward_room(part, 4, code, part == 2 ? 0.14 : 0.40);
        ivec3 c = bare ? ivec3(240, 0, 0) : code;
        int q = bare ? 2 : part;
        if (part == 2) mck_doll_box(from, dir, vec3(0.0, 18.0, 0.0), 0.0, vec3(8.0, 12.0, 4.0), mck_ward_room(2, 2, code, 0.14), 0.5, 2, 2, false, c, best, color);
        mck_doll_box(from, dir, vec3(-2.0, 6.0, 0.0), 0.0, vec3(4.0, 12.0, 4.0), g, 0.9, q, 4, false, c, best, color);
        mck_doll_box(from, dir, vec3(2.0, 6.0, 0.0), 0.0, vec3(4.0, 12.0, 4.0), g, 0.9, q, 4, true, c, best, color);
    }
    return vec4(color.rgb, color.a * mck_color.a);
}
