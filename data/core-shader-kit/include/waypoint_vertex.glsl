#version 330
// Core Shader Kit, waypoints: marker, beam and ground arrows in the world. The text display only carries the glyphs and stays near the
// player; the shader knows the camera, so it puts them at the real target, at any distance and without a server tick between.
#ifndef MCK_INTENSITY
void mck_waypoint_vertex() {
    vec2 corner = vec2(mck_corner >= 2 ? 1.0 : 0.0, mck_corner == 1 || mck_corner == 2 ? 1.0 : 0.0);
    ivec3 e0 = mck_ext(0), e7 = mck_ext(7);
    mck_c = vec4(vec2(mck_at) - corner * vec2(e0.rg) - vec2(0.0, corner.y * 2.0 - 1.0), vec2(e0.rg) + 1.0);
    mck_art_box = mck_c;
    vec4 nowhere = vec4(2.0, 2.0, 2.0, 1.0);
    vec3 seen = mat3(ModelViewMat) * mck_pos;                             // own display: at the eyes, or straight ahead in third person
    bool own = dot(mck_pos, mck_pos) < 12.0 || max(abs(seen.x), abs(seen.y)) < 1.0 && seen.z < 0.0 && seen.z > -4.8;
    if ((e0.b & 4) != 0 && !own) { mck_clip = nowhere; return; }
    bool fixed_ = (mck_style & MCK_PIN_STATIC) != 0;
    if (mck_kind == 13) {
        int n = ivec3(round(Color.rgb * 255.0)).b;
        float level;
        mat2x3 dot_ = mck_route_pair(n, 3.0, mck_cycle(480.0), level);
        vec3 at = dot_[0] + vec3(0.0, 0.06, 0.0), along = mck_dir(dot_[1]);
        vec3 side = mck_dir(vec3(-along.z, 0.0, along.x));
        float d = length(at);
        if (level < 0.0 || d > 44.0) { mck_clip = nowhere; return; }
        mck_pos = (at + side * (corner.x - 0.5) * 1.1 + along * (0.5 - corner.y) * 1.7) * 0.985;      // a little towards the camera: no flicker
        mck_tint = vec4(vec3(mck_ext(9)) / 255.0, smoothstep(1.2, 3.0, d) * (1.0 - smoothstep(30.0, 44.0, d)));
        mck_a = vec4(float(n), 0.0, 0.0, 0.0);
        return;
    }
    vec3 target;
    if (fixed_) {
        target.xz = mck_from_camera(ivec2(mck_int24(mck_ext(2)), mck_int24(mck_ext(3)))) + 0.5;
        target.y = float(e7.b * 2 - 64 - CameraBlockPos.y) + CameraOffset.y;
    } else {
        target.xz = mck_sent_target();
        target.y = float((int(round(Color.a * 255.0)) - 16) * 2 - 64 - CameraBlockPos.y) + CameraOffset.y;
        mck_tint = vec4(1.0);
    }
    float away = length(target + vec3(0.0, 0.8, 0.0));
    if (mck_kind == 12) {                                                 // beam: a strip that always faces the camera
        vec2 flat_ = target.xz / max(length(target.xz), 0.01);
        float near = min(1.0, 220.0 / max(length(target.xz), 1.0));       // a far one is drawn nearer and smaller, inside the view distance
        float width = max(1.0, length(target.xz) * near / 70.0);
        vec3 foot = target * near;
        mck_pos = foot + vec3(-flat_.y, 0.0, flat_.x) * (corner.x - 0.5) * width + vec3(0.0, (1.0 - corner.y) * 180.0 * near, 0.0);
        mck_a = vec4(180.0, width / near, 0.0, 0.0);
        mck_tint.a *= smoothstep(3.0, 9.0, length(target.xz));
        return;
    }
    vec3 eye = mat3(ModelViewMat) * (target + vec3(0.0, 2.4, 0.0));       // above the place, so that the ground stays free
    vec4 flat_ = ProjMat * vec4(eye, 1.0);
    vec2 half_ = ScreenSize * 0.5;
    float unit = max(1.0, floor(min(ScreenSize.y / 360.0, ScreenSize.x / 480.0)));       // window pixels per art pixel
    vec2 at = flat_.w > 0.05 ? flat_.xy / flat_.w * half_ : vec2(0.0);
    vec2 room = half_ - vec2(26.0, 30.0) * unit;
    float over = length(at / room);
    vec2 toward = vec2(0.0);
    if (flat_.w <= 0.05 || over > 1.0) {
        toward = flat_.w > 0.05 ? at : vec2(eye.x, min(eye.y, 0.0) - 0.35 * abs(eye.z));     // behind: along the lower edge, on the side to turn to
        toward /= max(length(toward), 0.001);
        at = toward / max(length(toward / room), 0.0001);
    }
    mck_size = vec2(e0.r + 1, 52.0);
    vec2 low = round(at + vec2(-0.5 * mck_size.x, -30.0) * unit);          // the icon's middle is 22 art pixels below the upper edge
    mck_clip = vec4((low + vec2(corner.x, 1.0 - corner.y) * mck_size * unit) / half_, -0.999, 1.0);
    mck_a = vec4(toward.x, -toward.y, length(toward) > 0.5 ? 1.0 : 0.0, away);
    mck_tint.a *= smoothstep(3.0, 8.0, away);
}
#endif
