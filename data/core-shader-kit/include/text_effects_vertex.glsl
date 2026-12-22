#version 330
// Core Shader Kit, text_effects: letters that move.
void mck_text_effects_vertex() {
    // Blue digit D marks a text effect without a HUD position.
    if (mck_index >= 0 && !mck_relocated) {
        ivec3 low = ivec3(round(Color.rgb * 255.0)) & 15;
        if (low.b == 13) { mck_effect = low.r; mck_param = low.g; }
    }
    if (mck_effect == 0) return;
    // For moving effects the parameter is the text scale: 0 or 1 chat and bars, 2 subtitle, 4 title.
    float size = 1.0;
    if (!mck_relocated && mck_param > 1 && (mck_effect == 1 || mck_effect == 2 || mck_effect == 6 || mck_effect == 8 || mck_effect == 10 || mck_effect == 14)) size = float(mck_param);
    float along = mck_gui ? mck_pos.x / size : dot(mck_pos + vec3(CameraBlockPos & 1023) - CameraOffset, vec3(40.0, 0.0, 40.0)) / size;
    int letter = gl_VertexID / 4;
    vec2 move = vec2(0.0);                                 // font pixels, y down
    if (mck_effect == 1) {                                 // wave
        move.y = 1.6 * mck_wave(900.0, -along / 48.0);
    } else if (mck_effect == 2) {                          // shake
        int beat = int(floor(mck_cycle(100.0) * 240.0));   // 20 small moves per second
        move = (vec2(mck_hash(ivec2(letter, beat)), mck_hash(ivec2(letter + 911, beat))) - 0.5) * 1.5;
    } else if (mck_effect == 6) {                          // glitch: a short burst every 3 seconds
        float phase = mck_cycle(400.0);
        int step_ = int(floor(phase * 45.0));
        if (phase < 0.14) move.x = (mck_hash(ivec2(letter / 3, step_)) - 0.5) * 5.0;
    } else if (mck_effect == 8) {                          // bounce: one letter after the other
        float t = fract(mck_cycle(720.0) - float(letter) * 0.055);
        move.y = -4.0 * max(0.0, sin(MCK_TAU * t)) * step(t, 0.5);
    } else if (mck_effect == 14) {                         // swing: letters lean left and right
        float top = mck_corner == 0 || mck_corner == 3 ? 1.0 : 0.0;
        move.x = top * 2.2 * mck_wave(600.0, -along / 120.0);
    } else if (mck_effect == 10 && mck_gui) {              // outline: one pixel of room around the glyph
        vec2 out_ = vec2(mck_corner >= 2 ? 1.0 : -1.0, mck_corner == 1 || mck_corner == 2 ? 1.0 : -1.0);
        mck_uv_now += out_ / 256.0;
        move = out_;
    }
    if (mck_gui) mck_pos.xy += move * size;
    else mck_shift += vec2(move.x, -move.y) * 0.025 * size;
    if (mck_gui) mck_unit = size;
}
