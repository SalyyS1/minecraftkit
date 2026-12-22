#version 330
// Core Shader Kit, world_fx: flat effects on a text display. Colour = colour of the effect.
// text_opacity is the clock (128 = start, 255 = end); the client interpolates it, so one command animates it.
// It is a signed byte: -128 to -1. A clock that starts below 128 would run backwards through zero.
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
    float d = length(p), a = atan(p.x, -p.y) / MCK_TAU + 0.5;
    float px = 1.0 / grid;                                 // half a pixel of the 1/16 block grid
    float t = clamp((mck_raw.a * 255.0 - 128.0) / 127.0, 0.0, 1.0);
    vec3 tint = mck_raw.rgb, hot = mix(tint, vec3(1.0), 0.65);

    if (style == 0) {                                      // telegraph circle: fills from the middle
        if (d > 1.0) return vec4(0.0);
        float rim = step(1.0 - 3.0 * px, d), front = step(abs(d - t), 1.6 * px);
        float inside = d < t ? 0.52 : 0.20;
        float hatch = d < t ? 0.12 * step(0.5, fract((p.x + p.y) * blocks * 0.9 - mck_cycle(400.0))) : 0.0;
        return vec4(mix(tint, hot, max(rim * 0.55, front)), max(max(rim, front) * 0.95, inside + hatch));
    }
    if (style == 1) {                                      // telegraph cone: points to the top of the glyph, 90 degrees
        float off = abs(atan(p.x, -p.y));
        if (d > 1.0 || off > MCK_TAU / 8.0) return vec4(0.0);
        float rim = max(step(1.0 - 3.0 * px, d), step((MCK_TAU / 8.0 - off) * d, 2.2 * px));
        float front = step(abs(d - t), 1.6 * px);
        return vec4(mix(tint, hot, max(rim * 0.55, front)), max(max(rim, front) * 0.95, d < t ? 0.52 : 0.20));
    }
    if (style == 2) {                                      // telegraph lane: fills from the bottom to the top
        vec2 q = abs(p);
        float along = (1.0 - p.y) * 0.5;
        float rim = step(1.0 - 3.0 * px, max(q.x, q.y));
        float chevron = step(0.72, fract((along * 2.0 + abs(p.x) * -0.5) * blocks * 0.5 - mck_cycle(600.0)));
        float front = step(abs(along - t), px);
        return vec4(mix(tint, hot, max(rim * 0.55, max(front, chevron * 0.35))), max(max(rim, front) * 0.95, (along < t ? 0.52 : 0.18) + 0.18 * chevron));
    }
    if (style == 3) {                                      // shockwave
        float r = 1.0 - (1.0 - t) * (1.0 - t);
        float wobble = 0.05 * (mck_noise(vec2(a * 26.0, 3.0)) - 0.5);
        float behind = r - d + wobble;
        if (behind < 0.0 || d > 1.0) return vec4(0.0);
        float band = 0.30 * (1.0 - 0.6 * t);
        float dust = mck_noise(vec2(a * 40.0, d * 9.0)) ;
        float v = smoothstep(band, 0.0, behind);
        float crest = step(behind, 2.5 * px + 0.02);
        return vec4(mix(tint, hot, max(crest, v * 0.4)), max(crest * 0.95, v * v * (0.35 + 0.65 * dust)) * (1.0 - t * t));
    }
    if (style == 4) {                                      // portal: opens with the clock
        float open = smoothstep(0.0, 1.0, t);
        float wob = 0.05 * mck_wave(120.0, 0.0) * sin(a * MCK_TAU * 3.0) + 0.06 * (mck_noise(vec2(a * 14.0, mck_cycle(20.0) * 256.0)) - 0.5);
        float r = d / max(open * 0.90, 0.01) + wob;
        if (r > 1.08) return vec4(0.0);
        vec2 q = mck_turn(2.6 * (1.0 - r) - MCK_TAU * mck_cycle(120.0)) * p;
        float n = mck_fbm(q * 3.4 + 7.0);
        vec3 deep = tint * 0.16;
        vec3 color = mix(deep, tint, smoothstep(0.42, 0.66, n));
        color = mix(color, hot, smoothstep(0.62, 0.80, n));
        color = mix(color * smoothstep(-0.2, 0.6, r), hot, smoothstep(0.84, 0.97, r));
        return vec4(color, r > 1.0 ? 0.55 : 0.97);
    }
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
        float ripple = smoothstep(0.12, 0.0, abs(d - fract(mck_cycle(420.0)) * 1.3));
        float spark = 0.5 + 0.5 * mck_wave(300.0, mck_hash(ivec2(round(id * 10.0))));
        float glow = pow(d, 4.0);
        return vec4(mix(tint, hot, max(glow * 0.6, line * (0.25 + 0.6 * ripple))), clamp(0.08 + 0.10 * spark + 0.55 * glow + line * (0.35 + 0.5 * ripple), 0.0, 0.95) * t);
    }
    if (style == 6) {                                      // rune circle: draws itself, then turns
        if (d > 1.0) return vec4(0.0);
        float turn = mck_cycle(60.0);
        float a1 = fract(a + turn), a2 = fract(a - turn * 2.0);
        float line = step(abs(d - 0.97), 1.6 * px) + step(abs(d - 0.76), px) + step(abs(d - 0.34), px);
        vec2 cell = vec2(floor(a1 * 24.0), 0.0);            // 24 runes in the outer ring, 3 x 5 pixels each
        vec2 rune = vec2(fract(a1 * 24.0) * 6.0 - 1.5, (0.93 - d) / 0.13 * 5.0);
        if (rune.x >= 0.0 && rune.x < 3.0 && rune.y >= 0.0 && rune.y < 5.0) {
            ivec2 bit = ivec2(rune);
            line += bit.x == 1 ? step(0.35, mck_hash(ivec2(int(cell.x), bit.y))) : step(0.5, mck_hash(ivec2(int(cell.x) + 40 * bit.x, bit.y + 60)));
        }
        for (int i = 0; i < 2; i++) {                       // two triangles
            vec2 q = mck_turn(-MCK_TAU * turn * 2.0 + float(i) * MCK_TAU / 6.0) * p;
            float tri = max(q.y, max(dot(q, vec2(0.8660254, -0.5)), dot(q, vec2(-0.8660254, -0.5))));
            line += step(abs(tri - 0.37), 0.9 * px);
        }
        float drawn = step(a2, t * 1.02);
        float glow = 0.22 * smoothstep(1.0, 0.2, d);
        float on = clamp(line, 0.0, 1.0) * drawn;
        return vec4(mix(tint, hot, on * 0.6), max(on * 0.95, glow * t));
    }
    if (style == 7) {                                      // slash: a crescent that sweeps with the clock
        float side = length(p - vec2(0.0, 0.42)) - 0.98;
        float body = 1.0 - d;
        float sweep = (atan(p.x, -p.y) / MCK_TAU * 2.2 + 0.5);   // 0 left tip, 1 right tip
        if (body < 0.0 || side < 0.0) return vec4(0.0);
        float head = t * 1.7;
        float age = head - sweep;
        float life = step(0.0, age) * smoothstep(0.75, 0.0, age);
        float core = smoothstep(0.30, 0.02, body);
        float streak = 0.55 + 0.45 * mck_noise(vec2(d * 42.0, sweep * 3.0 - t * 4.0));
        return vec4(mix(tint, hot, core), life * mix(streak * 0.75, 1.0, core));
    }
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
        float sweep = pow(1.0 - fract(a - mck_cycle(300.0)), 5.0) * step(d, 0.83) * 0.35;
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
        float band = smoothstep(0.10, 0.0, abs(at.y / full.y - 1.15 + 1.3 * mck_cycle(420.0)));
        float rim = step(side, 1.0), glow = smoothstep(7.0, 0.0, side);
        float spark = 0.5 + 0.5 * mck_wave(300.0, mck_hash(ivec2(id)));
        float shut = step(1.0 - t, 1.0 - abs(at.y + 0.5 - full.y * 0.5) / (full.y * 0.5) + 0.001);   // opens from the middle line
        return vec4(mix(tint, hot, max(rim * 0.7, line * (0.2 + 0.6 * band))), clamp(0.10 + 0.10 * spark + 0.35 * glow + rim + line * (0.32 + 0.5 * band), 0.0, 0.95) * shut);
    }
    // aura: rising motes in a soft ring, for healing and buffs
    float ring = smoothstep(0.30, 0.0, abs(d - 0.80)) * step(d, 1.0);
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
