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
// Pieces that grow in from the corners (frost, vines, ink, thorns), and fall when they break.
const vec3 MCK_FALL[8] = vec3[](vec3(0.10, 9.0, 1.0), vec3(0.28, -14.0, 0.8), vec3(0.00, 5.0, 1.2), vec3(0.36, -4.0, 0.9), vec3(0.18, 12.0, 1.1), vec3(0.44, -8.0, 0.8), vec3(0.06, -11.0, 1.0), vec3(0.32, 7.0, 1.2));
vec4 mck_growth(vec2 px, vec2 screen, vec3 tint, float power, float show, bool breaking, float lift) {
    if (abs(px.x - screen.x * 0.5) < 97.0 && px.y > screen.y - 25.0) return vec4(0.0);          // never over the hotbar
    int count = mck_cell(ivec2(81, 0)).r;
    float t = mck_on_steps(show, 18.0);
    float full = min(1.0, power * 1.25);
    for (int k = count - 1; k >= 0; k--) {
        ivec4 box = mck_box(k), how = mck_cell(ivec2(17 + k * 4, 0)), off = mck_cell(ivec2(18 + k * 4, 0));
        vec4 slot = MCK_SLOTS[min(how.g, 8)];
        vec2 origin = floor(slot.xy * (screen - vec2(box.zw))) + vec2(off.rg) - 128.0;
        ivec2 p = ivec2(px - origin);
        if (!breaking) {
            ivec4 cell = mck_piece(k, p);
            float late = float(how.b) / 255.0;
            float reach = clamp((smoothstep(0.0, 1.0, t) - late) / (1.0 - late), 0.0, 1.0) * full;
            float age = reach * 256.0 - float(cell.g);
            if (cell.a > 0 && age > 0.0) return vec4(mck_paint(cell, tint, lift + (age < 9.0 && t < 0.99 ? 1.0 : 0.0)), 1.0);
            continue;
        }
        float gone = 1.0 - t;                                  // 0 whole .. 1 fallen: a shiver, then every group falls on its own
        for (int g = 0; g < 8; g++) {
            float f = max(0.0, gone * 1.55 - 0.16 - MCK_FALL[g].x) * MCK_FALL[g].z;
            vec2 fall = floor(vec2(MCK_FALL[g].y * f * 1.4, f * f * screen.y * 1.15));
            if (gone > 0.0 && f == 0.0) fall = vec2(mod(floor(gone * 18.0) + float(g), 2.0), 0.0);
            ivec4 cell = mck_piece(k, p - ivec2(fall));
            // the cut ends at the border of the screen crumble first
            if (cell.a > 0 && (cell.b & 7) == g && float(cell.g) < full * 256.0 && (f == 0.0 || float(cell.g) > 16.0 + f * 190.0 + float((p.x * 7 + p.y * 3) % 5) * 6.0)) return vec4(mck_paint(cell, tint, f > 0.0 ? 1.0 : 0.0), 1.0);
        }
    }
    return vec4(0.0);
}

// The gust of petals. T: 0 nothing, 1 closed, 2 gone again. Pieces: 6 poses, 4 small ones, 2 big ones, the front, the filling.
const vec4 MCK_FLIGHT[17] = vec4[](   // start, height on the screen, first pose, swirl. Typed, so that groups and gaps stay
    vec4(-0.02, 0.18, 0.0, 26.0), vec4(0.03, 0.27, 3.0, 18.0), vec4(0.05, 0.71, 1.0, -30.0), vec4(0.10, 0.44, 4.0, 40.0), vec4(0.13, 0.83, 2.0, -16.0), vec4(0.15, 0.52, 5.0, 34.0),
    vec4(0.22, 0.12, 1.0, 22.0), vec4(0.24, 0.62, 0.0, -44.0), vec4(0.31, 0.35, 2.0, 28.0), vec4(0.04, 0.38, 6.0, 20.0), vec4(0.09, 0.09, 7.0, -14.0), vec4(0.17, 0.77, 8.0, 24.0), vec4(0.20, 0.31, 9.0, -30.0), vec4(0.27, 0.90, 6.0, -12.0),
    vec4(0.12, 0.58, 7.0, 36.0), vec4(0.02, 0.80, 10.0, -20.0), vec4(0.30, 0.20, 11.0, 26.0));
float mck_gust_edge(float y, float T, vec2 screen) {
    float e = T * T * (3.0 - 2.0 * T);                          // slow in, fast, slow out
    float bow = 46.0 * sin(y / screen.y * 3.6 + 0.5) - 20.0 * sin(y / screen.y * 8.3 + 2.0 + T * 3.0);
    return floor(mix(-150.0, screen.x + 70.0, e) + bow * (1.0 - 0.4 * T));
}
vec4 mck_gust(vec2 px, vec2 screen, vec3 tint, float T) {
    T = mck_on_steps(T, 16.0);
    vec4 seen = vec4(0.0);
    for (int i = 0; i < 17; i++) {
        vec4 f = MCK_FLIGHT[i];
        float go = (T * 0.5 - f.x * 0.62) / 0.62;
        if (go <= 0.0 || go >= 1.0) continue;
        float curl = smoothstep(0.25, 0.5, go) * (1.0 - smoothstep(0.55, 0.85, go)) * go * 9.0;
        vec2 at = vec2(mix(-40.0, screen.x + 40.0, go * go * (3.0 - 2.0 * go)), f.y * screen.y + f.w * sin(go * 4.6)) + vec2(sin(curl), -cos(curl)) * f.w * 0.55 * smoothstep(0.2, 0.45, go) * (1.0 - smoothstep(0.6, 0.9, go));
        int pose = int(f.z);
        if (pose < 6) pose = (pose + int(T * 16.0) / 2) % 6;
        ivec4 cell = mck_piece(pose, ivec2(px - floor(at)));
        if (cell.a > 0) { seen = vec4(mck_paint(cell, tint, pose >= 6 && pose < 10 ? -1.0 : 0.0), 1.0); if (pose != 11) return seen; }
    }
    bool leaving = T > 1.0;
    float x = leaving ? mck_gust_edge(screen.y - px.y, T - 1.0, screen) - px.x + 98.0 : px.x - mck_gust_edge(px.y, T, screen);
    if (leaving ? x > 0.0 && x < 98.0 : x >= 0.0) {             // the uneven front itself; what lies behind it is closed
        ivec4 cell = mck_piece(12, ivec2(leaving ? 97.0 - x : x, mod(px.y, 252.0)));
        if (leaving) cell = mck_piece(12, ivec2(97.0 - (98.0 - x), mod(px.y, 252.0)));
        if (cell.a > 0) return vec4(mck_paint(cell, tint, 0.0), 1.0);
        return seen;
    }
    if (leaving && x >= 98.0) return seen;
    const vec4 SHADE[8] = vec4[](vec4(0.07, 0.16, 11.0, 0.5), vec4(0.21, 0.72, 10.0, 0.3), vec4(0.29, 0.79, 11.0, 0.3), vec4(0.41, 0.24, 10.0, 0.6), vec4(0.62, 0.61, 11.0, 0.4), vec4(0.69, 0.09, 10.0, 0.5), vec4(0.86, 0.38, 11.0, 0.6), vec4(0.90, 0.47, 10.0, 0.6));
    for (int i = 0; i < 8; i++) {                               // behind the front: a flat colour with the shadows of a few big petals
        vec4 f = SHADE[i];
        ivec4 cell = mck_piece(int(f.z), ivec2(px - floor(vec2(f.x * screen.x + (T - 1.0) * 90.0 * f.w, f.y * screen.y))));
        if (cell.a > 0) return vec4(mix(mck_ramp(tint, 2.0), mck_ramp(tint, 1.0), 0.45), 1.0);
    }
    return vec4(mck_paint(mck_piece(13, ivec2(mod(px, 128.0))), tint, 0.0), 1.0);
}

// Flames: drawings on the lower edge, taller towards the corners. x: place (-1 left .. 1 right), size, first drawing, how much lower.
const vec4 MCK_FIRE[21] = vec4[](
    vec4(-0.60, 1.0, 2.0, 18.0), vec4(0.71, 1.0, 1.0, 14.0), vec4(-0.20, 1.0, 3.0, 40.0), vec4(0.30, 1.0, 0.0, 44.0),
    vec4(-0.97, 0.0, 0.0, 0.0), vec4(0.99, 0.0, 2.0, 0.0), vec4(-0.80, 0.0, 3.0, 13.0), vec4(0.85, 0.0, 1.0, 9.0), vec4(-0.44, 1.0, 1.0, 16.0), vec4(0.55, 1.0, 3.0, 19.0),
    vec4(-0.90, 1.0, 2.0, 5.0), vec4(0.93, 1.0, 0.0, 3.0), vec4(-0.68, 1.0, 0.0, 12.0), vec4(0.64, 2.0, 2.0, 6.0), vec4(-0.33, 2.0, 1.0, 9.0), vec4(0.12, 2.0, 3.0, 13.0), vec4(0.40, 2.0, 0.0, 10.0), vec4(-0.08, 2.0, 2.0, 15.0),
    vec4(-0.53, 2.0, 3.0, 6.0), vec4(0.78, 2.0, 1.0, 4.0), vec4(-0.77, 2.0, 0.0, 5.0));
vec4 mck_fire(vec2 px, vec2 screen, vec3 tint, float power, float show) {
    float up = smoothstep(0.0, 1.0, mck_on_steps(show, 14.0)) * min(1.0, 0.30 + power * 0.9) * step(0.004, power);
    int beat = mck_frame(9.0);
    vec4 seen = vec4(0.0);
    for (int i = 20; i >= 0; i--) {
        vec4 f = MCK_FIRE[i];
        int kind = int(f.y) * 4 + (int(f.z) + beat + i / 3) % 4;
        ivec2 size = mck_box(kind).zw;
        vec2 at = floor(vec2(screen.x * (0.5 + 0.5 * f.x) - float(size.x) * 0.5, screen.y - (float(size.y) - f.w) * up));
        ivec4 cell = mck_piece(kind, ivec2(px - at));
        if (cell.a > 0) return vec4(mck_paint(cell, tint, 0.0), 1.0);
    }
    for (int i = 0; i < 9; i++) {                               // sparks rise on typed lanes
        float lane = fract(float(i) * 0.379 + 0.07), go = fract(mck_cycle(300.0 + float(i * i % 5) * 60.0) + float(i) * 0.27);
        lane = lane < 0.5 ? lane * 0.62 : 1.0 - (1.0 - lane) * 0.62;
        vec2 at = floor(vec2(lane * screen.x + 9.0 * sin(go * 9.0 + float(i)), screen.y * (1.0 - go * 0.62 * up)));
        ivec4 cell = mck_piece(12 + (go > 0.6 ? 1 + i % 3 : 0), ivec2(px - at));
        if (cell.a > 0 && up > 0.2 && go < 0.92) return vec4(mck_paint(cell, tint, go > 0.75 ? -2.0 : 0.0), 1.0);
    }
    return vec4(0.0);
}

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

    if (style == 1) {                                      // low health: thorns close in and flinch with a calm heartbeat
        float t = mck_cycle(1080.0);
        float beat = t < 0.10 ? 1.0 : t > 0.22 && t < 0.30 ? 0.5 : 0.0;
        return mck_growth(px, screen, mck_overlay_tint(mck_own_tint()), power * (0.86 + 0.14 * beat), show, false, beat > 0.7 ? 1.0 : 0.0);
    }
    if (style == 2 || style == 16)                         // freeze, and the same frost breaking off
        return mck_growth(px, screen, mck_overlay_tint(mck_own_tint()), power, show, style == 16, 0.0);
    if (style == 3) return mck_fire(px, screen, mck_overlay_tint(mck_own_tint()), power, show);
    if (style == 4) return mck_growth(px, screen, mck_overlay_tint(mck_own_tint()), power, show, false, 0.0);   // poison: a creeper
    if (style == 5) {                                      // cinematic bars: red = height, 255 is a quarter of the screen
        float bar = floor(power * 0.25 * screen.y * show + 0.5);
        return side.y < bar ? vec4(mck_overlay_tint(vec3(0.03, 0.025, 0.04)), 1.0) : vec4(0.0);
    }
    if (style == 6) return mck_gust(px, screen, mck_raw.rgb, show);            // wipe: a gust of petals closes the screen
    if (style == 17) return mck_gust(px, screen, mck_raw.rgb, 2.0 - show);     // wipe_out: the same gust moves on
    if (style == 7) {                                      // iris: a circle that closes on the middle
        float r = (1.0 - show) * length(vec2(screen.x / screen.y, 1.0));
        float d = length(c);
        if (d < r) return vec4(0.0);
        return vec4(mck_raw.rgb + 0.25 * step(d - r, 0.025), 1.0);
    }
    if (style == 8) {                                      // hurt direction: green = angle, 0 front, 64 right, 128 behind
        float want = mck_raw.g * 255.0 / 256.0 * MCK_TAU;
        float a = mck_angle(c.x, -c.y);
        float away = abs(mod(a - want + MCK_TAU * 1.5, MCK_TAU) - MCK_TAU * 0.5);
        float d = length(c);
        float w = 0.62 * (1.0 - (d - 0.50) / 0.16);          // a blade: wide inside, pointed outside
        float arc = step(away, w) * step(0.50, d) * step(d, 0.66);
        float soft = (1.0 - smoothstep(0.0, 0.9, away)) * smoothstep(0.55, 1.5, round_);
        vec3 red = mix(vec3(0.95, 0.24, 0.16), vec3(0.62, 0.05, 0.10), smoothstep(0.52, 0.66, d));
        red = mix(red, vec3(1.0, 0.80, 0.62), step(d, 0.53) * arc);
        return vec4(red, max(arc * 0.92, soft * 0.55) * power * show);
    }
    if (style == 9) {                                      // speed lines
        float a = mck_angle(c.y, c.x) / MCK_TAU * 90.0;
        float lane = floor(a), h = mck_hash(ivec2(int(lane), 77));
        float run = fract(mck_cycle(1200.0 + floor(h * 5.0) * 120.0) + h);
        float start = mix(1.5, 0.55, power) + 0.35 * h;
        float line = step(0.62, h) * step(start, round_ + 0.25 * run) * step(abs(fract(a) - 0.5), 0.10 + 0.22 * round_);
        return vec4(mck_overlay_tint(vec3(1.0, 0.985, 0.95)), line * 0.62 * smoothstep(start - 0.3, 1.7, round_) * show * step(0.004, power));
    }
    if (style == 11) {                                     // vignette in any colour: four woven steps, uneven like a worn lens
        vec3 own = mck_overlay_tint(vec3(0.0));
        const float WEAVE[16] = float[](0.0, 8.0, 2.0, 10.0, 12.0, 4.0, 14.0, 6.0, 3.0, 11.0, 1.0, 9.0, 15.0, 7.0, 13.0, 5.0);
        float bend = 0.07 * sin(c.x * 2.3 + 0.8) + 0.05 * sin(c.y * 3.1 - c.x * 1.4 + 2.0);
        float a = smoothstep(1.24 - 0.72 * power, 1.78 - 0.30 * power, round_ + bend) * 4.0;
        ivec2 w = ivec2(px) & 3;
        float step_ = floor(a + WEAVE[w.y * 4 + w.x] / 16.0) / 4.0;
        return vec4(mix(own * 1.15 + 0.02, own * 0.72, step_), step_ * (0.55 + 0.38 * power) * show * step(0.004, power));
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
            paint = mix(mix(own, low, step(3.0, mod(px.y, 4.0)) * 0.7), mix(own, vec3(1.0), 0.6), (1.0 - smoothstep(0.0, 26.0, head - from)));
        } else {                                           // ink: a blot that spreads from the middle
            float n = mck_fbm(px * 0.035 + 11.0) * 0.75 + mck_fbm(px * 0.012 + 3.0) * 0.55;
            float reach = show * (length(vec2(screen.x / screen.y, 1.0)) + 0.95) - 0.55 - length(c) + (n - 0.62) * 1.25;
            on = step(0.0, reach);
            paint = mix(mix(own, lit, 0.7), own, smoothstep(0.0, 0.16, reach));
        }
        return on > 0.0 ? vec4(paint, 1.0) : vec4(0.0);
    }
    // void: arms of ink reach in and curl
    return mck_growth(px, screen, mck_overlay_tint(mck_own_tint()), power * (0.97 + 0.03 * step(0.5, mck_cycle(420.0))), show, false, 0.0);
}
