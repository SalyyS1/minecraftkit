#version 330
// Core Shader Kit, waypoints: marker, beam, ground arrow.
// Art of a marker: icon 19 x 19 at 0 0, cells of 6 x 9 (0 to 9, point, k, m) at 20 0, the name as a line of 14 pixels below.
vec4 mck_waypoint_color() {
    vec2 q = floor(mck_local * mck_size);
    float mid = floor(mck_size.x * 0.5);
    vec4 color = mck_art_at(q.y >= 12.0 && q.y < 31.0 && abs(q.x - mid) < 9.6 ? vec2(q.x - mid + 9.5, q.y - 12.0) : vec2(-1.0));
    bool edge = mck_a.z > 0.5;
    if (color.a < 0.5 && edge) color = mck_tip(q + 0.5 - vec2(mid + 0.5, 21.5), mck_a.xy, 18.0, vec3(1.0, 0.93, 0.78));
    if (color.a < 0.5 && !edge && q.y < 12.0) color = mck_art_at(vec2(q.x, q.y + 20.0 + 1.0));       // the name above the icon
    if (color.a < 0.5 && q.y >= 33.0 && q.y < 42.0) {                     // the distance below it
        float d = mck_a.w;
        bool far = d >= 1000.0;
        int n = int(floor(far ? d / 100.0 : d)), len = n >= 1000 ? 4 : n >= 100 ? 3 : n >= 10 ? 2 : 1;
        int total = len + (far ? 3 : 1);
        float x = q.x - floor(mid - float(total * 5) * 0.5);
        int cell = int(floor(x / 5.0));
        for (int k = 0; k < 2; k++) {
            int c = cell - k, sign_ = 12;
            if (c < 0 || c >= total) continue;
            int digits = far ? len + 1 : len;                             // 12.3km: the point stands before the last digit
            if (far && c == len - 1) sign_ = 10;
            else if (c < digits) {
                int from = far ? (c < len - 1 ? len - 1 - c : 0) : len - 1 - c, v = n;
                for (int j = 0; j < from; j++) v /= 10;
                sign_ = v % 10;
            } else if (far && c == digits) sign_ = 11;
            float in_ = x - float(c * 5);
            if (in_ >= 0.0 && in_ < 6.0) { vec4 t = mck_art_at(vec2(20.0 + float(sign_ * 6) + in_, q.y - 33.0)); if (t.a > 0.5 && (color.a < 0.5 || t.r > color.r)) color = t; }
        }
    }
    return vec4(color.rgb, color.a > 0.5 ? mck_color.a : 0.0);
}

// Beam: whole pixels of 1/8 block, a bright core, a darker rim, sparks that rise.
vec4 mck_beam_color() {
    float x = floor((mck_local.x - 0.5) * mck_a.y * 8.0), y = floor((1.0 - mck_local.y) * mck_a.x * 8.0);
    float side = abs(x + 0.5), half_ = mck_a.y * 4.0;
    float t = mck_cycle(400.0) * 512.0;
    int column = int(x) + 64;
    float speed = 1.0 + float(column & 1);
    float r = mck_hash(ivec2(column, int(floor((y - t * speed) / 5.0)) & 1023));
    float fade = 1.0 - smoothstep(0.25, 1.0, y / (mck_a.x * 8.0));
    float core = side < half_ * 0.3 ? 0.62 : side < half_ * 0.62 ? 0.34 : 0.0;
    if (r > 0.80 && side < half_) core = min(core + 0.38, 0.95);
    if (y < 24.0) core = max(core, side < half_ * (1.0 - y / 24.0) ? 0.45 : 0.0);
    vec3 tone = side < half_ * 0.3 ? mix(mck_color.rgb, vec3(1.0, 0.98, 0.90), 0.55) : mck_color.rgb;
    return vec4(r > 0.80 ? mix(tone, vec3(1.0, 0.98, 0.90), 0.5) : tone, core * fade * mck_color.a);
}

// Ground arrow on a grid of 16 x 16 pixels: a broad head with a notch, dark rim, light front edge.
vec4 mck_guide_color() {
    vec2 q = floor(mck_local * 16.0);
    float across = abs(q.x - 7.5) - 0.5, y = q.y - across;
    if (y < 1.0 || y > 8.0 || across > 7.0) return vec4(0.0);
    bool rim = y < 2.0 || y > 7.0 || across > 6.0;
    vec3 tone = y < 3.0 ? mix(mck_color.rgb, vec3(1.0, 0.97, 0.88), 0.6) : y > 5.0 ? mck_color.rgb * 0.78 : mck_color.rgb;
    return vec4(rim ? mck_color.rgb * 0.30 : tone, mck_color.a);
}
