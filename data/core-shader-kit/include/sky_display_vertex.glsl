#version 330
// Core Shader Kit, sky_display: a text display whose glyph becomes the sky, behind everything else.
void mck_sky_display_vertex() {
    vec2 at = vec2(mck_corner >= 2 ? 1.0 : -1.0, mck_corner == 0 || mck_corner == 3 ? 1.0 : -1.0);
    mck_clip = mck_gui ? vec4(2.0, 2.0, 2.0, 1.0) : vec4(at, 0.99999, 1.0);      // just in front of the far plane
    vec4 far = inverse(ProjMat * ModelViewMat) * vec4(at, 1.0, 1.0);
    mck_pos = far.xyz / far.w;                                                   // becomes the view direction
}
