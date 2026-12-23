#ifndef MCK_MCK_SCREEN_DRAWN_GLSL
#define MCK_MCK_SCREEN_DRAWN_GLSL
// Core Shader Kit, screen effects with a drawing: the painted overlays of the kit, by number, over the changed picture. Same source as the glyphs in a title.
#include <mck:screen_effect.glsl>
#include <mck:palette.glsl>
uniform sampler2D SheetSampler;        // the drawing, the same picture as in the glyph of the overlay
vec4 mck_raw = vec4(0.0);
ivec4 mck_fx = ivec4(0);
#define Sampler0 SheetSampler
vec4 mck_uv_box() { return vec4(0.0); }
#include <mck:sheets_fragment.glsl>
#include <mck:overlays_fragment.glsl>
#undef Sampler0
vec3 mck_drawn(vec3 under, int style, float power, float show) {
    int c = int(round(Tint.r * 31.0)) << 11 | int(round(Tint.g * 63.0)) << 5 | int(round(Tint.b * 31.0));
    mck_fx.w = style;
    mck_raw = vec4(power, float(c >> 8) / 255.0, float(c & 255) / 255.0, show);
    vec4 over = mck_overlay_color();
    return mix(under, over.rgb, over.a);
}
#endif
