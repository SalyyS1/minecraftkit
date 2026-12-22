#version 330
// Core Shader Kit, overlays: one glyph that covers the whole screen.
// Colour: red = strength. green, blue = parameters. fade, wipe and iris use the colour as a colour
// and the opacity (title fade-in and fade-out) as their clock.
// Every overlay is drawn on the GUI pixel grid.

// Tint of an overlay whose red byte is its strength: green and blue hold a colour as 5, 6 and 5 bits. 0 = its own colour.
vec3 mck_overlay_tint(vec3 own) {
    int c = int(round(mck_raw.g * 255.0)) << 8 | int(round(mck_raw.b * 255.0));
    return c == 0 ? own : vec3(c >> 11, c >> 5 & 63, c & 31) / vec3(31.0, 63.0, 31.0);
}
// 0 far away .. 1 closed. The clock of a wipe runs over the screen from left to right; n (0..1) staggers its pieces.
float mck_wipe_open(float along, float n, float show) { return clamp(show * 1.95 - along * 0.75 - n * 0.18, 0.0, 1.0); }
vec4 mck_overlay_color() {
    vec2 screen = max(mck_size, vec2(1.0));
    vec2 px = floor(mck_local * screen);
    vec2 p = (px + 0.5) / screen;                          // 0..1
    vec2 c = (px + 0.5 - screen * 0.5) / (screen.y * 0.5); // centre 0, top and bottom -1..1
    float power = mck_raw.r, show = mck_raw.a;
    vec2 side = min(px, screen - 1.0 - px);
    float edge = min(side.x, side.y);                      // pixels to the nearest screen edge
    float round_ = length(c * vec2(0.62, 1.0));            // 1 near the edge on every aspect ratio
    int style = mck_fx.w;

    if (style == 0) return mck_raw;                        // fade

    if (style == 1) {                                      // low health: a calm heartbeat
        float t = mck_cycle(1080.0);
        float beat = exp(-t * 7.0) + 0.7 * exp(-abs(t - 0.24) * 11.0);
        float a = smoothstep(1.35 - 0.75 * power, 1.45, round_ + 0.10 * beat * power);
        float grain = mck_noise(px * 0.11) * 0.30;
        vec3 red = mck_overlay_tint(vec3(0.62, 0.05, 0.09));
        red = mix(red, mck_raw.gb == vec2(0.0) ? red * vec3(0.45, 0.2, 0.55) : red * 0.45, smoothstep(0.9, 1.5, round_));
        return vec4(red, clamp(a * (0.80 + 0.25 * beat + grain), 0.0, 0.92) * show * step(0.004, power));
    }
    if (style == 2) {                                      // freeze: crystals grow in from the edges
        float reach = power * 0.34 * screen.y;
        float big = 1.0e6, second = 1.0e6; vec2 cell = floor(px / 26.0); float tone = 0.0;
        for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) {
            vec2 n = cell + vec2(x, y);
            vec2 q = (n + vec2(mck_hash(ivec2(n)), mck_hash(ivec2(n) + 57))) * 26.0;
            float d = dot(abs(px - q), vec2(1.0, 0.75));
            if (d < big) { second = big; big = d; tone = mck_hash(ivec2(n) + 131); } else second = min(second, d);
        }
        float grow = reach * (0.45 + 0.95 * tone) - edge;
        if (grow < 0.0 || power < 0.004) return vec4(0.62, 0.84, 1.0, 0.16 * power * smoothstep(0.7, 1.5, round_) * show);
        float rim = step(second - big, 1.6);
        vec3 ice = mix(vec3(0.55, 0.78, 0.96), vec3(0.88, 0.96, 1.0), tone * 0.8);
        ice *= mck_overlay_tint(vec3(1.0));
        ice = mix(ice, vec3(1.0), rim * 0.85);
        ice += 0.35 * step(0.985, mck_hash(ivec2(px))) * max(0.0, mck_wave(500.0, mck_hash(ivec2(px) + 9)));
        float a = mix(0.30, 0.85, clamp(grow / (reach + 1.0) + 0.45 * rim, 0.0, 1.0));
        return vec4(ice, a * show);
    }
    if (style == 3) {                                      // burn: flames along the bottom and the sides
        float t = mck_cycle(6.0) * 256.0;
        float wide = side.x / (screen.y * 0.5);
        float tall = (screen.y - px.y) / screen.y;
        float n = mck_fbm(vec2(px.x * 0.055, px.y * 0.040 + t * 1.7)) * 0.75 + 0.25 * mck_noise(vec2(px.x * 0.16, px.y * 0.10 + t * 4.0));
        float heat = n * 1.25 + power * 0.42 - 0.40 - min(tall * 1.55, wide * 1.5 + tall * 0.35);
        if (heat <= 0.0 || power < 0.004) return vec4(1.0, 0.45, 0.10, 0.22 * power * smoothstep(0.75, 1.5, round_) * show);
        vec3 fire = heat < 0.08 ? vec3(0.62, 0.10, 0.06) : heat < 0.17 ? vec3(0.90, 0.30, 0.07) : heat < 0.28 ? vec3(0.98, 0.58, 0.12) : vec3(1.0, 0.88, 0.45);
        return vec4(fire, clamp(0.55 + heat * 1.6, 0.0, 0.94) * show);
    }
    if (style == 4) {                                      // poison: slow green swirl and rising bubbles
        float swirl = mck_fbm(mck_turn(0.5 * round_ + 0.3 * mck_wave(60.0, 0.0)) * c * 2.2 + 5.0);
        float a = smoothstep(1.15 - 0.6 * power, 1.6, round_ + 0.55 * (swirl - 0.4));
        vec3 own = mck_overlay_tint(vec3(0.52, 0.76, 0.18));
        vec3 green = mix(own * vec3(0.31, 0.53, 0.55), own, swirl);
        for (int i = 0; i < 14; i++) {
            float id = mck_hash(ivec2(i, 5));
            float rise = fract(mck_cycle(100.0 + floor(id * 60.0)) + mck_hash(ivec2(i, 9)));
            float x = i % 2 == 0 ? id * 0.16 : 1.0 - id * 0.16;
            vec2 q = vec2(x * screen.x + 4.0 * sin(rise * 22.0 + id * 9.0), (1.05 - rise * 0.9) * screen.y);
            float r = 2.0 + 5.0 * mck_hash(ivec2(i, 3)), d = length(px + 0.5 - q);
            if (d < r && id < power + 0.15) {
                float shell = step(r - 1.3, d);
                float shine = step(length(px + 0.5 - q + r * 0.35), 1.1);
                return vec4(mix(own * 0.9, mix(own, vec3(1.0), 0.55), max(shell, shine)), mix(0.35, 0.9, max(shell, shine)) * show * (1.0 - rise * 0.6));
            }
        }
        return vec4(green, clamp(a, 0.0, 0.80) * show * step(0.004, power));
    }
    if (style == 5) {                                      // cinematic bars: red = height, 255 is a quarter of the screen
        float bar = floor(power * 0.25 * screen.y * show + 0.5);
        return side.y < bar ? vec4(mck_overlay_tint(vec3(0.03, 0.025, 0.04)), 1.0) : vec4(0.0);
    }
    if (style == 6) {                                      // wipe: petals fly over the screen and close it
        float cell = 22.0;
        vec2 q = px + vec2(0.0, 0.35 * px.x);
        float best = -1.0; float tone = 0.0;
        for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) {
            vec2 n = floor(q / cell) + vec2(x, y);
            float h = mck_hash(ivec2(n) + 300);
            float open = show * 1.75 - (n.x * cell) / screen.x * 0.62 - h * 0.12;
            vec2 d = mck_turn(h * 6.28 + show * 2.5) * (q - (n + 0.5) * cell) / (cell * clamp(open, 0.0, 1.0) * 1.35 + 0.001);
            float petal = 1.0 - length(vec2(d.x, d.y * 1.55 + 0.35 * d.x * d.x));
            if (open > 0.0 && petal > 0.0 && h + 1.0 > best) { best = h + 1.0; tone = h - 0.18 * step(petal, 0.16); }
        }
        if (show > 0.985) return vec4(mck_raw.rgb, 1.0);
        return best < 0.0 ? vec4(0.0) : vec4(mck_raw.rgb * mix(mix(0.80, 1.08, tone), 1.0, smoothstep(0.8, 1.0, show)), 1.0);
    }
    if (style == 7) {                                      // iris: a circle that closes on the middle
        float r = (1.0 - show) * length(vec2(screen.x / screen.y, 1.0));
        float d = length(c);
        if (d < r) return vec4(0.0);
        return vec4(mck_raw.rgb + 0.25 * step(d - r, 0.025), 1.0);
    }
    if (style == 8) {                                      // hurt direction: green = angle, 0 front, 64 right, 128 behind
        float want = mck_raw.g * 255.0 / 256.0 * MCK_TAU;
        float a = atan(c.x, -c.y);
        float away = abs(mod(a - want + MCK_TAU * 1.5, MCK_TAU) - MCK_TAU * 0.5);
        float d = length(c);
        float w = 0.62 * (1.0 - (d - 0.50) / 0.16);          // a blade: wide inside, pointed outside
        float arc = step(away, w) * step(0.50, d) * step(d, 0.66);
        float soft = smoothstep(0.9, 0.0, away) * smoothstep(0.55, 1.5, round_);
        vec3 red = mix(vec3(0.95, 0.24, 0.16), vec3(0.62, 0.05, 0.10), smoothstep(0.52, 0.66, d));
        red = mix(red, vec3(1.0, 0.80, 0.62), step(d, 0.53) * arc);
        return vec4(red, max(arc * 0.92, soft * 0.55) * power * show);
    }
    if (style == 9) {                                      // speed lines
        float a = atan(c.y, c.x) / MCK_TAU * 90.0;
        float lane = floor(a), h = mck_hash(ivec2(int(lane), 77));
        float run = fract(mck_cycle(1200.0 + floor(h * 5.0) * 120.0) + h);
        float start = mix(1.5, 0.55, power) + 0.35 * h;
        float line = step(0.62, h) * step(start, round_ + 0.25 * run) * step(abs(fract(a) - 0.5), 0.10 + 0.22 * round_);
        return vec4(mck_overlay_tint(vec3(1.0, 0.985, 0.95)), line * 0.62 * smoothstep(start - 0.3, 1.7, round_) * show * step(0.004, power));
    }
    if (style == 11) {                                     // vignette: soft, still, any colour
        vec3 own = mck_overlay_tint(vec3(0.0));
        float grain = (mck_hash(ivec2(px)) - 0.5) * 0.05;  // breaks the bands of a dark gradient
        float a = smoothstep(1.30 - 0.85 * power, 1.75 - 0.35 * power, round_ + grain);
        return vec4(own, a * (0.55 + 0.40 * power) * show * step(0.004, power));
    }
    if (style >= 12 && style <= 15) {                      // wipes: #RRGGBB, clock = opacity
        vec3 own = mck_raw.rgb, lit = own * 1.12 + 0.05, low = own * 0.78;
        if (show > 0.985) return vec4(own, 1.0);
        vec3 paint = own; float on = 0.0;
        if (style == 12) {                                 // hexagons that grow until they touch
            vec2 s = vec2(28.0, 48.497);
            vec2 u = mod(px, s) - s * 0.5, v = mod(px - s * 0.5, s) - s * 0.5;
            vec2 g = dot(u, u) < dot(v, v) ? u : v;
            vec2 id = floor((px - g) / 14.0 + 0.5);
            float open = mck_wipe_open((px.x - g.x) / screen.x, mck_hash(ivec2(id)), show);
            float d = max(abs(g.x), dot(abs(g), vec2(0.5, 0.8660254)));
            on = step(d, open * 14.6 - 0.01);
            paint = mix(mix(low, own, mck_hash(ivec2(id) + 5)), lit, step(open * 14.6 - 1.6, d));
        } else if (style == 13) {                          // blocks that drop into place
            vec2 id = floor(px / 20.0), g = mod(px, 20.0);
            float open = mck_wipe_open((id.x * 20.0) / screen.x, mck_hash(ivec2(id)), show);
            float size = floor(open * 10.0 + 0.5);
            vec2 q = abs(g - 9.5);
            on = step(max(q.x, q.y), size);
            float light = step(size - 1.6, max(q.x, q.y)) * sign(-(g.x - 9.5) - (g.y - 9.5) + 0.01);
            paint = mix(low, own, 0.5 + 0.5 * mck_hash(ivec2(id) + 5)) * (1.0 + 0.16 * light);
        } else if (style == 14) {                          // scanline: lines slide in from both sides, a bright head in front
            float row = floor(px.y / 4.0), h = mck_hash(ivec2(int(row), 3));
            float from = mod(row, 2.0) == 0.0 ? px.x : screen.x - 1.0 - px.x;
            float head = (show * 1.35 - h * 0.30) * screen.x;
            on = step(from, head);
            paint = mix(mix(own, low, step(3.0, mod(px.y, 4.0)) * 0.7), mix(own, vec3(1.0), 0.6), smoothstep(26.0, 0.0, head - from));
        } else {                                           // ink: a blot that spreads from the middle
            float n = mck_fbm(px * 0.035 + 11.0) * 0.75 + mck_fbm(px * 0.012 + 3.0) * 0.55;
            float reach = show * (length(vec2(screen.x / screen.y, 1.0)) + 0.95) - 0.55 - length(c) + (n - 0.62) * 1.25;
            on = step(0.0, reach);
            paint = mix(mix(own, lit, 0.7), own, smoothstep(0.0, 0.16, reach));
        }
        return on > 0.0 ? vec4(paint, 1.0) : vec4(0.0);
    }
    // void: dark tendrils that breathe
    float swirl = mck_fbm(c / max(length(c), 0.05) * 3.1 + c * 0.55 + vec2(9.0, 40.0 - 6.0 * mck_wave(12.0, 0.0)));
    float a = smoothstep(1.35 - 0.95 * power, 1.45 - 0.45 * power, round_ + 0.55 * (swirl - 0.45));
    vec3 own = mck_overlay_tint(vec3(0.42, 0.16, 0.66));
    vec3 deep = mix(own * 0.13 + vec3(0.0, 0.0, 0.01), own, smoothstep(0.55, 0.85, swirl) * (1.0 - a * 0.75));
    return vec4(deep, a * 0.95 * show * step(0.004, power));
}
