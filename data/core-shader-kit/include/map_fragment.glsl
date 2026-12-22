#version 330
// Core Shader Kit, minimap: colours. Needs map_common_fragment.glsl.
vec4 mck_map_color() {
    vec2 p = (mck_local - 0.5) * mck_size;
    vec2 cell = abs(floor(p) + 0.5);
    if (mck_place.y == 0 && length(cell) > 0.5 * mck_size.x) return vec4(0.0);
    vec2 at = mck_a.xy + (mck_b.xy * p.x - mck_b.zw * p.y) * mck_a.z;
    if (any(lessThan(at, vec2(0.0))) || any(greaterThanEqual(at, mck_c.zw))) return vec4(0.0);
    // Sharp texels with a soft edge of one window pixel, so that a turning map does not crawl.
    vec2 wide = vec2(clamp(mck_a.z / mck_a.w, 0.02, 1.0));
    vec2 f = at - 0.5, i = floor(f);
    f = clamp((f - i - 0.5) / wide + 0.5, 0.0, 1.0);
    ivec2 q = ivec2(i);
    vec4 a = mck_art_texel(q), b = mck_art_texel(q + ivec2(1, 0)), c = mck_art_texel(q + ivec2(0, 1)), d = mck_art_texel(q + ivec2(1, 1));
    vec4 color = mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
    vec4 one = mck_art_texel(ivec2(floor(at)));
    if (one.a < 0.5) return vec4(0.0);
    float lamp = one.a < 0.99 ? 1.0 : 0.0;                                // alpha 250: a lamp or a lit window, it stays bright at night
    color.rgb /= max(color.a, 0.01);
    return vec4(color.rgb * mix(mck_color.rgb, vec3(1.0), lamp), mck_color.a);
}

vec4 mck_pin_color() {
    vec2 q = floor(mck_local * mck_size) + 0.5 - mck_size * 0.5;
    if (mck_fx.z == 13) return vec4(abs(q.x) + abs(q.y) > 1.5 ? vec3(0.12, 0.09, 0.12) : mck_color.rgb, mck_color.a);
    vec2 fine = (mck_local - 0.5) * mck_size;
    bool turned = abs(mck_b.y) > 0.001 || mck_b.x < 0.999;
    vec2 at = turned ? vec2(mck_b.x * fine.x + mck_b.y * fine.y, mck_b.x * fine.y - mck_b.y * fine.x) : q;
    vec4 color = mck_art_at(at + mck_c.zw * 0.5) * mck_color;
    if (color.a < 0.05 && mck_a.z > 0.5) color = mck_tip(q, mck_a.xy, 0.5 * min(mck_size.x, mck_size.y) - 0.5, vec3(1.0, 0.93, 0.78)) * vec4(vec3(1.0), mck_color.a);
    return color;
}

// Sheet of the world map: the art is a frame of 48 x 48 pixels, corners of 20 pixels, its edges and middle repeat.
vec4 mck_sheet_color() {
    vec2 p = floor(mck_local * mck_size) + 0.5;
    vec2 q = p - (floor(mck_a.xy - mck_a.zw) - 14.0), size = ceil(mck_a.zw * 2.0) + 28.0;
    vec4 color = vec4(0.0);
    if (all(greaterThan(q, vec2(0.0))) && all(lessThan(q, size))) {
        vec2 end = size - q, at;
        at.x = q.x < 20.0 ? q.x : end.x < 20.0 ? 48.0 - end.x : 20.0 + mod(q.x - 20.0, 8.0);
        at.y = q.y < 20.0 ? q.y : end.y < 20.0 ? 48.0 - end.y : 20.0 + mod(q.y - 20.0, 8.0);
        color = mck_art_at(at);
    }
    return color.a > 0.5 ? vec4(color.rgb, mck_color.a) : vec4(0.05, 0.04, 0.08, 0.62 * mck_color.a);
}

// "-128 64 1032": art = cells of 6 x 9 pixels, 0 to 9, minus.
vec4 mck_coords_color() {
    vec2 p = floor(mck_local * mck_size);
    ivec3 v = ivec3(round(mck_a.xyz));
    int chars[3], total = 0;
    for (int i = 0; i < 3; i++) {
        int n = abs(v[i]), len = 1;
        for (int j = 0; j < 7; j++) if (n >= 10) { n /= 10; len++; }
        chars[i] = len + (v[i] < 0 ? 1 : 0);
        total += chars[i];
    }
    float wide = float(total * 5 + 2 * 5);
    float x = p.x - floor((mck_size.x - wide) * 0.5);
    for (int i = 0; i < 3; i++) {
        float mine = float(chars[i] * 5);
        if (x >= -1.0 && x < mine) {
            int cell = int(floor(x / 5.0));
            vec4 sum = vec4(0.0);
            for (int k = 0; k < 2; k++) {                                 // the shadow of a digit reaches into the next cell
                int c = cell - k;
                if (c < 0 || c >= chars[i]) continue;
                int from = chars[i] - 1 - c, n = abs(v[i]);
                for (int j = 0; j < from; j++) n /= 10;
                int sign_ = v[i] < 0 && c == 0 ? 10 : n % 10;
                vec2 in_ = vec2(x - float(c * 5), p.y);
                if (in_.x < 6.0) { vec4 t = mck_art_at(vec2(float(sign_ * 6) + in_.x, in_.y)); if (t.a > 0.5 && (sum.a < 0.5 || t.r > sum.r)) sum = t; }
            }
            return sum * mck_color;
        }
        x -= mine + 5.0;
    }
    return vec4(0.0);
}
