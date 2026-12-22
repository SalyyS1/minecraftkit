#version 330
// Core Shader Kit, minimap. Needs map_common_vertex.glsl.
#ifndef MCK_INTENSITY
// The GUI half: tiles, markers, compass letters, route dots, the sheet of the world map.
void mck_map_vertex() {
    vec2 corner = vec2(mck_corner >= 2 ? 1.0 : 0.0, mck_corner == 1 || mck_corner == 2 ? 1.0 : 0.0);
    ivec3 e0 = mck_ext(0), e1 = mck_ext(1), e6 = mck_ext(6), e7 = mck_ext(7);
    float width = float(e0.r + 1);
    mck_c = vec4(vec2(mck_at) - corner * vec2(e0.rg) - vec2(0.0, corner.y * 2.0 - 1.0), vec2(e0.rg) + 1.0);
    mck_art_box = mck_c;

    int line = int(round(mck_pos.x - floor(mck_screen.x * 0.5) - corner.x * width));
    float turn = float((line >> 10 & 127) - 64) * 2.0;
    float since = mod(GameTime * 24000.0 - float(line >> 17 & 7) + 4.0, 8.0) - 4.0;
    float yaw = (float(line & 1023) + turn * clamp(since - 1.0, -1.0, 1.0)) / 1024.0 * MCK_TAU;
    int zoom = line >> 20 & 3;
    bool world = zoom == 3, turning = !world && (line >> 22 & 1) == 1;
    float up = turning ? yaw : MCK_TAU * 0.5;                          // the direction that is up on the map, 180 degrees = north
    vec2 ahead = vec2(-sin(up), cos(up)), right = vec2(-cos(up), -sin(up));

    float gui = max(1.0, round(ScreenSize.x / mck_screen.x));          // window pixels per GUI pixel
    float across = float(e6.r << 8 | e6.g), texel = max(1.0, float(e1.b));
    vec2 mini = vec2(e1.rg);
    vec2 middle = floor(mck_slot.xy * mck_screen) + mck_slot.zw + mck_move - floor(mck_slot.xy * mini) + mini * 0.5;
    float scale = float(zoom + 1);                                     // GUI pixels per block
    vec2 centre = vec2(0.0);                                           // the block in the middle, seen from the camera
    if (world) {
        float whole = min(mck_screen.y - 46.0, mck_screen.x - 40.0) * gui / across;      // window pixels per block, the same for every glyph
        scale = (whole >= 1.0 ? floor(whole) : 1.0 / ceil(1.0 / max(whole, 0.001))) / gui;       // whole numbers stay sharp
        middle = floor(mck_screen * 0.5) + vec2(0.0, 4.0);
        mini = vec2(across * scale);
        centre = mck_from_camera(ivec2(mck_int24(mck_ext(4)), mck_int24(mck_ext(5))));
    }
    vec2 half_ = mini * 0.5;
    bool square = world || e6.b == 1;
    mck_place = ivec2(world ? 2 : 1, square ? 1 : 0);
    bool hidden = (e0.b & (world ? 2 : 1)) == 0;

    if (mck_kind == 9) {                                               // sheet under the world map
        mck_size = mck_screen;
        mck_pos.xy = corner * mck_screen;
        mck_a = vec4(middle, half_);
        if (!world) mck_pos.x = -9999.0;
        return;
    }
    if (mck_kind == 7) {                                               // one tile, cut out by the fragment stage
        vec2 start = mck_from_camera(ivec2(mck_int24(mck_ext(2)), mck_int24(mck_ext(3))));
        mck_size = mini;
        mck_a = vec4((centre - start) / texel, 1.0 / (scale * texel), gui);
        mck_b = vec4(right, ahead);
#ifndef MCK_SEE_THROUGH
        mck_tint.rgb = mix(vec3(1.0), min(texelFetch(Sampler2, ivec2(0, 15), 0).rgb * 1.15 + 0.1, 1.0), world ? 0.35 : 0.75);   // daylight now
#endif
        vec2 far = max(-mck_a.xy, mck_a.xy - mck_c.zw);                // a tile that cannot be seen costs nothing
        hidden = hidden || max(far.x, far.y) > length(half_) * mck_a.z + 1.0;
        mck_pos.xy = hidden ? vec2(-9999.0) : middle - half_ + corner * mini;
        return;
    }

    vec2 away = vec2(0.0);
    float level = 1.0;
    if (mck_kind == 13) {                                              // dots of a route
        int n = ivec3(round(Color.rgb * 255.0)).b;
        vec3 at = mck_route_dot(n, 5.0 / scale, mck_cycle(600.0), level).xyz;
        away = at.xz;
        mck_size = vec2(3.0);
        mck_tint.rgb = vec3(mck_ext(9)) / 255.0;
        hidden = level < 0.0;
    } else if ((mck_style & MCK_PIN_LETTER) != 0) {
        away = centre + vec2(ivec2(mck_int24(mck_ext(2)), mck_int24(mck_ext(3)))) * 100000.0;
    } else if ((mck_style & MCK_PIN_SELF) != 0) {
        away = vec2(0.0);
    } else if ((mck_style & MCK_PIN_STATIC) != 0) {
        away = mck_from_camera(ivec2(mck_int24(mck_ext(2)), mck_int24(mck_ext(3)))) + 0.5;
    } else {
        away = mck_sent_target();
        mck_tint.rgb = vec3(1.0);
    }
    away -= centre;
    vec2 on = vec2(dot(away, right), -dot(away, ahead)) * scale;
    bool letter = (mck_style & MCK_PIN_LETTER) != 0;
    vec2 edge = half_ - (letter ? 0.0 : world ? -1.0 : 4.0);
    float over = square ? max(abs(on.x) / edge.x, abs(on.y) / edge.y) : length(on) / edge.x;
    mck_a = vec4(0.0);
    if (over > 1.0) {
        if ((mck_style & MCK_PIN_CLAMP) == 0 && !letter) hidden = true;
        mck_a = vec4(on / max(length(on), 0.001), letter ? 0.0 : 1.0, 0.0);
        on /= over;
    }
    float heading = (mck_style & MCK_PIN_TURNS) != 0 ? yaw - up : 0.0;
    mck_b = vec4(cos(heading), sin(heading), 0.0, 0.0);
    vec2 put = middle + on + (world ? vec2(e7.rg) - 128.0 : vec2(0.0));
    put = round((put - mck_size * 0.5) * gui) / gui;
    mck_pos.xy = hidden ? vec2(-9999.0) : put + corner * mck_size;
}

// Coordinates of the camera, written by the shader itself.
void mck_coords_vertex() {
    vec2 corner = vec2(mck_corner >= 2 ? 1.0 : 0.0, mck_corner == 1 || mck_corner == 2 ? 1.0 : 0.0);
    ivec3 e0 = mck_ext(0);
    mck_c = vec4(vec2(mck_at) - corner * vec2(e0.rg) - vec2(0.0, corner.y * 2.0 - 1.0), vec2(e0.rg) + 1.0);
    vec3 whole = floor(-CameraOffset - vec3(0.0, 1.6, 0.0));
    mck_a = vec4(vec3(CameraBlockPos) + whole, 0.0);
    mck_pos.xy = mck_origin + corner * mck_size;
}
#endif
