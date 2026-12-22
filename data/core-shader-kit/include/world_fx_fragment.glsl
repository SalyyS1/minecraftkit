#version 330
// Core Shader Kit, world_fx: flat effects on a text display. Colour = colour of the effect.
// text_opacity is the clock (128 = start, 255 = end); the client interpolates it, so one command animates it.
// It is a signed byte: -128 to -1. A clock that starts below 128 would run backwards through zero.

// ---- marks on the ground. Pieces of the sheet: 0 rim (one long brush stroke), 1 ground, 2 sign.
// d: pixels inwards from the edge, u: pixels along the edge, go: 0..1 where the danger has arrived, at: pixel, mid: the middle.
vec4 mck_mark(float d, float u, float round_, float go, ivec2 at, vec2 mid, vec3 tint, float t) {
    if (d < 0.0) return vec4(0.0);
    float now = t > 0.90 ? (t > 0.95 ? 2.0 : 1.0) : 0.0;                 // the last tenth is the warning: everything flares
    float laps = max(1.0, round(round_ / 256.0));
    float x = u / round_ * 256.0 * laps;
    float stroke = fract(u / round_ * 2.0 + 0.13);                       // two brushes start on opposite sides
    ivec4 cell = mck_piece(0, ivec2(int(mod(x, 256.0)), int(d)));
    if (cell.a > 0 && stroke < t * 5.0) return vec4(mck_paint(cell, tint, now + (stroke > t * 5.0 - 0.06 ? 2.0 : 0.0)), 0.96);
    if (d < 7.0) return vec4(0.0);                                       // nothing leaks out of the painted rim
    ivec2 half_ = mck_box(2).zw / 2;
    ivec4 sign_ = mck_piece(2, at - ivec2(mid) + half_);
    if (sign_.a > 0 && float(sign_.g) < (t - 0.10) * 420.0) return vec4(mck_paint(sign_, tint, now), 0.96);
    float ragged = float(int(mod(u * 0.37 + float(at.x + at.y), 5.0))) * 0.006;
    float come = t - go + ragged;                                        // above 0: the danger is here
    ivec4 ground = mck_piece(1, ivec2(mod(vec2(at), 64.0)));
    if (come > 0.0) {
        if (come < 0.035 && t < 0.97) return vec4(mck_ramp(tint, 4.0 + now), 0.92);
        if (ground.a > 0) return vec4(mck_paint(ground, tint, 1.0 + now), 0.90);
        return (at.x + at.y * 2) % 4 == 0 ? vec4(mck_ramp(tint, 2.0 + now), 0.85) : vec4(mck_ramp(tint, 1.0 + now), 0.42);
    }
    return ground.a > 0 && ground.r >= 16 ? vec4(mck_paint(ground, tint, 0.0), 0.62) : vec4(0.0);
}
// Edge of a rounded rectangle: x = pixels inwards, y = pixels along the edge, clockwise from the top left.
vec2 mck_edge(vec2 at, vec2 full, float r) {
    vec2 p = at + 0.5, q = min(p, full - p);
    float d = min(q.x, q.y);
    if (q.x < r && q.y < r) d = r - length(vec2(r) - q);
    float u = q.y <= q.x ? (p.y < full.y * 0.5 ? p.x : full.x + full.y + full.x - p.x) : (p.x > full.x * 0.5 ? full.x + p.y : 2.0 * full.x + full.y + full.y - p.y);
    return vec2(d, u);
}

// ---- portal. Pieces: 0-2 torn edge, 3 sky, 4 far hills, 5 near hills, 6 bough, 7-11 drifting bits.
vec4 mck_portal(vec2 at, vec2 full, vec3 a, vec3 b, vec3 tint, float t) {
    t = mck_on_steps(t, 24.0);
    // A slit first, it hesitates, then it is pulled open.
    vec2 part = vec2(0.10 + 0.90 * smoothstep(0.42, 0.92, t), smoothstep(0.0, 0.40, t) * (t < 0.5 ? 0.94 : 1.0)) * step(0.02, t);
    vec2 size = max(floor(full * part * 0.5) * 2.0, vec2(4.0)), corner = floor((full - size) * 0.5);
    vec2 p = at - corner;
    int beat = mck_frame(8.0);
    for (int i = 0; i < 6; i++) {                                         // bits cross the opening, some of them come out
        float go = fract(mck_cycle(140.0 + float(i % 3) * 30.0) + float(i) * 0.29);
        vec2 q = vec2(full.x * (0.08 + 0.84 * fract(float(i) * 0.43 + 0.2)) + 7.0 * sin(go * 8.0 + float(i) * 2.0), full.y * (1.04 - go * 1.02));
        ivec4 cell = mck_piece(7 + (i + beat / 3) % 5, ivec2(at - floor(q)));
        if (cell.a > 0 && t > 0.9) return vec4(mck_paint(cell, tint, 0.0), 1.0);
    }
    if (any(lessThan(p, vec2(0.0))) || any(greaterThanEqual(p, size))) return vec4(0.0);
    vec2 edge = mck_edge(p, size, min(5.0, min(size.x, size.y) * 0.5));
    if (edge.x < 0.0) return vec4(0.0);
    ivec4 rim = mck_piece(beat % 3, ivec2(int(mod(edge.y + float(beat / 3) * 5.0, 126.0)), int(edge.x)));
    if (rim.a > 0) return vec4(mck_paint(rim, tint, 0.0), 1.0);
    // Behind it every layer moves with the eye, so it is a window and not a picture.
    vec3 eye = mck_dir(mck_world);
    vec2 look = clamp(vec2(dot(eye, a), dot(eye, b)) / max(abs(dot(eye, cross(a, b))), 0.25), -1.6, 1.6);
    vec2 foot = vec2(at.x - full.x * 0.5, at.y - full.y);
    ivec4 cell = mck_piece(6, ivec2(vec2(size.x - 1.0 - p.x, p.y) + floor(look * vec2(-2.0, 2.0)) + vec2(23.0, 0.0)));
    if (cell.a > 0) return vec4(mck_paint(cell, tint, 0.0), 1.0);
    vec2 q = foot + floor(look * 7.0);
    cell = mck_piece(5, ivec2(q + vec2(63.0, 62.0)));
    if (cell.a == 0) cell = mck_piece(4, ivec2(foot + floor(look * 18.0) + vec2(58.0, 49.0)));
    if (cell.a == 0) cell = mck_piece(3, ivec2(clamp(foot + floor(look * 26.0) + vec2(60.0, 92.0), vec2(0.0), vec2(111.0, 95.0))));
    return vec4(mck_paint(cell, tint, 0.0), 1.0);
}

// ---- impact: the ground splits, dust and stones fly out. Uses the sheet of the marks: 2 sign, 3-5 dust, 6-7 stones.
const vec3 MCK_DUST[19] = vec3[](   // direction in turns, how far, drawing. Typed: three clouds and gaps between them
    vec3(0.02, 0.96, 3.0), vec3(0.055, 0.80, 4.0), vec3(0.085, 1.00, 5.0), vec3(0.16, 0.88, 3.0), vec3(0.27, 0.97, 5.0), vec3(0.30, 0.78, 3.0), vec3(0.335, 0.92, 4.0), vec3(0.42, 0.99, 3.0), vec3(0.53, 0.84, 4.0),
    vec3(0.57, 0.97, 3.0), vec3(0.60, 0.74, 5.0), vec3(0.71, 0.93, 3.0), vec3(0.80, 0.99, 4.0), vec3(0.835, 0.82, 3.0), vec3(0.92, 0.95, 5.0), vec3(0.12, 0.62, 6.0), vec3(0.37, 0.70, 7.0), vec3(0.65, 0.58, 6.0), vec3(0.88, 0.66, 7.0));
vec4 mck_impact(vec2 at, vec2 full, vec3 tint, float t) {
    if (t < 0.004) return vec4(0.0);                       // nothing before the blow
    t = mck_on_steps(t, 11.0);
    vec2 mid = floor(full * 0.5), from = at - mid;
    float out_ = 1.0 - mck_pow(1.0 - t, 3.0), radius = min(mid.x, mid.y);
    for (int i = 0; i < 19; i++) {
        vec3 f = MCK_DUST[i];
        float far = radius * f.y * out_ * 0.94;
        vec2 q = floor(vec2(sin(f.x * MCK_TAU), -cos(f.x * MCK_TAU)) * far);
        int kind = int(f.z) < 6 && t > 0.70 ? 5 : int(f.z);
        ivec4 cell = mck_piece(kind, ivec2(from - q) + mck_box(kind).zw / 2);
        if (cell.a > 0 && !(t > 0.82 && (int(at.x) + int(at.y)) % 2 == 0)) return vec4(mck_paint(cell, tint, t < 0.2 ? 1.0 : 0.0), 0.96);
    }
    ivec4 split = mck_piece(2, ivec2(from) + mck_box(2).zw / 2);
    if (split.a > 0 && !(t > 0.75 && (int(at.x) + int(at.y)) % 2 == 0)) return vec4(mck_paint(split, tint, t < 0.3 ? 2.0 : 0.0), 0.96);
    ivec4 ground = mck_piece(1, ivec2(mod(at, 64.0)));                    // a ring of scorched ground follows the dust
    float r = length(from), ring = radius * out_;
    return ground.a > 0 && ground.r >= 16 && r < ring && r > ring - radius * 0.5 * (1.0 - t) ? vec4(mck_paint(ground, tint, 0.0), 0.6) : vec4(0.0);
}

// ---- slash: the loaded brush of the sheet travels along an arc and dries out behind.
vec4 mck_slash(vec2 at, vec2 full, vec3 tint, float t) {
    t = mck_on_steps(t, 8.0);
    float radius = full.x * 0.80;                          // the whole arc, 0.64 radians to both sides, fits into the quad
    vec2 from = at + 0.5 - vec2(full.x * 0.5, radius + 3.0);
    float r = length(from), u = mck_angle(from.x, -from.y) / 0.64;              // -1 .. 1 along the arc
    float head = -1.0 + 2.25 * (1.0 - (1.0 - t) * (1.0 - t));
    float behind = (head - u) * 0.62 - max(0.0, t - 0.62) * 0.1;
    if (abs(u) > 1.0 || behind < 0.0 || behind > 1.0) return vec4(0.0);
    float thick = 24.0 * clamp(full.x / 72.0, 0.6, 1.6);
    float slim = min(1.0, 0.10 + 2.0 * (1.0 - abs(u)));                   // both ends of the arc run out in a point
    ivec4 cell = mck_piece(0, ivec2(int((1.0 - behind) * 219.0), int(((radius - r) / thick * 30.0 - 16.0) / slim + 16.0)));
    if (cell.a == 0 || float(cell.g) + float(int(radius - r) * 37 % 64) < (t - 0.45) * 620.0) return vec4(0.0);
    return vec4(mck_paint(cell, tint, t < 0.3 ? 1.0 : 0.0), 1.0);
}

vec4 mck_world_fx_color() {
    int style = mck_fx.w;
    vec2 p = mck_local * 2.0 - 1.0;                        // -1..1, y down
    // Blocks per quad along both sides, from screen derivatives, rounded so that the pixel grid does not swim.
    vec2 lx = dFdx(mck_local), ly = dFdy(mck_local);
    vec3 wx = dFdx(mck_world), wy = dFdy(mck_world);
    float area = lx.x * ly.y - ly.x * lx.y;
    area = abs(area) < 1.0e-12 ? 1.0e-12 : area;
    vec2 size = vec2(length(wx * ly.y - wy * lx.y), length(wy * lx.x - wx * ly.x)) / abs(area);
    size = clamp(round(2.0 * size) / 2.0, 0.5, 32.0);
    float blocks = max(size.x, size.y);
    float grid = blocks * 8.0;
    if (style < 10 || style > 11) p = (floor(p * grid) + 0.5) / grid;
    float d = length(p), a = mck_angle(p.x, -p.y) / MCK_TAU + 0.5;
    float px = 1.0 / grid;                                 // half a pixel of the 1/16 block grid
    float t = clamp((mck_raw.a * 255.0 - 128.0) / 127.0, 0.0, 1.0);
    vec3 tint = mck_raw.rgb, hot = mix(tint, vec3(1.0), 0.65);

    ivec2 at = ivec2(floor(mck_local * size * 16.0));       // 1/16 block pixels, the pixels of the sheet
    vec2 full = size * 16.0, mid = floor(full * 0.5), from = vec2(at) + 0.5 - mid;
    if (style == 0 || style == 6) {                        // telegraph circle; runes is the same painter with a calm sheet
        float radius = min(mid.x, mid.y), r = length(from), turn = mck_angle(from.x, -from.y) / MCK_TAU + 0.5;
        if (style == 6) turn = fract(turn + mck_on_steps(mck_cycle(30.0), 240.0));
        return mck_mark(radius - r, turn * MCK_TAU * radius, MCK_TAU * radius, style == 6 ? 2.0 : r / radius, at, mid, tint, style == 6 ? t * 0.88 : t);
    }
    if (style == 1) {                                      // telegraph cone: points to the top of the glyph, 90 degrees
        float radius = min(mid.x, mid.y), r = length(from), off = MCK_TAU / 8.0 - abs(mck_angle(from.x, -from.y));
        float side = sin(off) * r, bow = radius - r;
        if (off < 0.0 || bow < 0.0) return vec4(0.0);
        float u = bow < side ? (0.25 * MCK_TAU - off * sign(from.x)) * radius : from.x < 0.0 ? r : 2.6 * radius + r;
        return mck_mark(min(side, bow), u, 3.6 * radius, r / radius, at, vec2(-999.0), tint, t);
    }
    if (style == 2) {                                      // telegraph lane: fills from the bottom to the top
        vec2 edge = mck_edge(vec2(at), full, 5.0);
        return mck_mark(edge.x, edge.y, 2.0 * (full.x + full.y), 1.0 - (float(at.y) + 0.5) / full.y, at, mid, tint, t);
    }
    if (style == 3) return mck_impact(vec2(at), full, tint, t);
    if (style == 4) return mck_portal(vec2(at), full, mck_dir(wx * ly.y - wy * lx.y) * sign(area), mck_dir(wy * lx.x - wx * ly.x) * sign(area), tint, t);
    if (style == 5) {                                      // shield: hexagons, brightest at the rim
        if (d > 1.0) return vec4(0.0);
        float bulge = asin(min(d, 0.999)) / max(d, 0.001) * 0.72;
        vec2 h = p * bulge * 5.0 + vec2(0.0, 40.0);
        vec2 s = vec2(1.0, 1.7320508);
        vec2 u = mod(h, s) - s * 0.5, v = mod(h - s * 0.5, s) - s * 0.5;
        vec2 g = dot(u, u) < dot(v, v) ? u : v;
        vec2 id = h - g;
        vec2 e = abs(g);
        float wall = max(e.x, dot(e, vec2(0.5, 0.8660254)));
        float line = step(0.44, wall);
        float ripple = (1.0 - smoothstep(0.0, 0.12, abs(d - fract(mck_cycle(420.0)) * 1.3)));
        float spark = 0.5 + 0.5 * mck_wave(300.0, mck_hash(ivec2(round(id * 10.0))));
        float glow = mck_pow(d, 4.0);
        return vec4(mix(tint, hot, max(glow * 0.6, line * (0.25 + 0.6 * ripple))), clamp(0.08 + 0.10 * spark + 0.55 * glow + line * (0.35 + 0.5 * ripple), 0.0, 0.95) * t);
    }
    if (style == 7) return mck_slash(vec2(at), full, tint, t);
    if (style == 9) {                                      // tech ring: segments, ticks and a sweeping sector, no symbols
        if (d > 1.0) return vec4(0.0);
        float a1 = fract(a + mck_cycle(80.0)), a2 = fract(a - mck_cycle(140.0));
        float line = step(abs(d - 0.95), 1.4 * px) * step(0.06, fract(a1 * 4.0));
        line += step(abs(d - 0.83), 2.6 * px) * step(fract(a2 * 12.0), 0.55) * 0.8;
        line += step(0.88, d) * step(d, 0.93) * step(fract(a * 72.0), 0.22) * 0.7;
        line += step(abs(d - 0.52), px) * step(0.5, fract(a1 * 3.0));
        vec2 q = abs(p);
        line += step(min(q.x, q.y), px) * step(0.60, max(q.x, q.y)) * step(max(q.x, q.y), 0.76);
        line += step(min(q.x, q.y), px) * step(max(q.x, q.y), 0.10);
        float sweep = mck_pow(1.0 - fract(a - mck_cycle(300.0)), 5.0) * step(d, 0.83) * 0.35;
        float on = clamp(line, 0.0, 1.0) * step(fract(a + 0.5), t * 1.02);
        return vec4(mix(tint, hot, on * 0.45), max(on * 0.95, (0.10 + sweep) * t));
    }
    if (style == 10 || style == 11) {                      // wall: a rectangular field. target: four corner brackets
        vec2 at = floor(mck_local * size * 16.0), full = size * 16.0;
        vec2 q = min(at, full - 1.0 - at);                 // 1/16 block pixels to the nearest side
        float side = min(q.x, q.y);
        if (style == 11) {
            float arm = min(full.x, full.y) * 0.22;
            float push = floor((1.0 - t) * min(full.x, full.y) * 0.16);
            vec2 e = q - push;
            float on = step(0.0, min(e.x, e.y)) * step(min(e.x, e.y), 1.9) * step(max(e.x, e.y), arm);
            vec2 m = abs(at + 0.5 - full * 0.5);
            on = max(on, step(min(m.x, m.y), 1.0) * step(max(m.x, m.y), arm * 0.45));
            return vec4(mix(tint, hot, 0.35 + 0.3 * mck_wave(900.0, 0.0)), on * 0.95);
        }
        vec2 h = at / 8.0 + 0.03, s = vec2(1.0, 1.7320508);
        vec2 u = mod(h, s) - s * 0.5, v = mod(h - s * 0.5, s) - s * 0.5;
        vec2 g = abs(dot(u, u) < dot(v, v) ? u : v);
        vec2 id = floor((h - (dot(u, u) < dot(v, v) ? u : v)) * 4.0 + 0.5);
        float line = step(0.44, max(g.x, dot(g, vec2(0.5, 0.8660254))));
        float band = (1.0 - smoothstep(0.0, 0.10, abs(at.y / full.y - 1.15 + 1.3 * mck_cycle(420.0))));
        float rim = step(side, 1.0), glow = (1.0 - smoothstep(0.0, 7.0, side));
        float spark = 0.5 + 0.5 * mck_wave(300.0, mck_hash(ivec2(id)));
        float shut = step(1.0 - t, 1.0 - abs(at.y + 0.5 - full.y * 0.5) / (full.y * 0.5) + 0.001);   // opens from the middle line
        return vec4(mix(tint, hot, max(rim * 0.7, line * (0.2 + 0.6 * band))), clamp(0.10 + 0.10 * spark + 0.35 * glow + rim + line * (0.32 + 0.5 * band), 0.0, 0.95) * shut);
    }
    // aura: rising motes in a soft ring, for healing and buffs
    float ring = (1.0 - smoothstep(0.0, 0.30, abs(d - 0.80))) * step(d, 1.0);
    float glow = 0.0;
    for (int i = 0; i < 10; i++) {
        float h = mck_hash(ivec2(i, 21)), go = fract(mck_cycle(300.0 + floor(h * 4.0) * 60.0) + h);
        float b = float(i) / 10.0 * MCK_TAU + go * 1.2;
        vec2 q = abs(p - vec2(sin(b), cos(b)) * (0.92 - go * 0.75));
        float s = 0.075 * (1.0 - go);
        glow = max(glow, step(min(q.x, q.y), px) * step(max(q.x, q.y), s));
    }
    return vec4(mix(tint, hot, max(glow, 0.3 * ring)), max(glow * 0.95, ring * 0.42) * t);
}
