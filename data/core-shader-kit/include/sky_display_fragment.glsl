#version 330
// Core Shader Kit, sky_display. text_opacity (128 to 255) fades the sky in and out.
#moj_import <mck:moods.glsl>
vec4 mck_sky_display_color() {
    return vec4(mck_mood_dome(mck_fx.w, normalize(mck_world)), clamp((mck_raw.a * 255.0 - 128.0) / 127.0, 0.0, 1.0));
}
