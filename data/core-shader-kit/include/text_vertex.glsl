#version 330
// Core Shader Kit: vertex stage of every text shader (GUI, signs, name tags, text displays).
// The inputs, Sampler0, Sampler2 and the imported uniform blocks are the game's interface.
#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <minecraft:projection.glsl>
#moj_import <minecraft:globals.glsl>
#moj_import <mck:base.glsl>
#moj_import <mck:palette.glsl>

in vec3 Position;
in vec4 Color;
in vec2 UV0;
#ifndef MCK_SEE_THROUGH
in ivec2 UV2;
uniform sampler2D Sampler2;
#endif
#ifndef MCK_INTENSITY
uniform sampler2D Sampler0;
#endif

out vec4 mck_color;          // tint times light
out vec2 mck_uv;
out vec2 mck_local;          // 0..1 inside the quad, y down
out vec2 mck_plane;          // GUI pixels, or blocks for text in the world
out vec3 mck_world;          // camera relative position
out vec3 mck_uv_a;           // the quad's UV corners, see mck_uv_box() in the fragment stage
out vec3 mck_uv_b;
flat out vec4 mck_raw;       // the colour exactly as the server sent it
flat out ivec4 mck_fx;       // effect, param, glyph kind, glyph style
flat out ivec2 mck_place;    // x: 1 in the GUI, 0 in the world. y: palette index or -1
flat out vec2 mck_size;      // size of a stamped glyph in GUI pixels
flat out vec4 mck_a;         // numbers of one glyph kind, see its own file
flat out vec4 mck_b;
flat out vec4 mck_c;

vec3 mck_pos = vec3(0.0);
vec4 mck_tint = vec4(1.0);
vec2 mck_uv_now = vec2(0.0);
vec2 mck_shift = vec2(0.0);          // movement of world text, in view space blocks
float mck_unit = 1.0;          // GUI units per font pixel
int mck_corner = 0;          // 0 top left, 1 bottom left, 2 bottom right, 3 top right
bool mck_gui = false;
vec2 mck_screen = vec2(1.0);        // GUI size, for example 427 x 240
int mck_effect = 0, mck_param = 0, mck_index = -1, mck_kind = 0, mck_style = 0;
bool mck_relocated = false;
ivec2 mck_at = ivec2(0);      // stamped glyph: this corner in the font texture, and the way to its next marker pixel
int mck_step = 1;
vec4 mck_clip = vec4(0.0);    // a glyph kind that sets this chooses its own place on the screen

#moj_import <mck:text_features_vertex.glsl>

void main() {
    mck_pos = Position;
    mck_tint = Color;
    mck_uv_now = UV0;
    mck_corner = gl_VertexID % 4;
    mck_gui = ProjMat[3][3] > 0.5;                       // orthographic projection
    mck_screen = ceil(abs(2.0 / vec2(ProjMat[0][0], ProjMat[1][1])) - 0.01);
    mck_size = vec2(0.0);
    mck_a = vec4(0.0);
    mck_b = vec4(0.0);
    mck_c = vec4(0.0);
    mck_place = ivec2(mck_gui ? 1 : 0, 0);
    mck_index = mck_find_trigger(Color.rgb);
    if (mck_index >= 0) mck_tint.rgb = MCK_PALETTE[mck_index];

    mck_text_features_vertex();

    gl_Position = ProjMat * (ModelViewMat * vec4(mck_pos, 1.0) + vec4(mck_shift, 0.0, 0.0));
    if (mck_clip.w > 0.0) gl_Position = mck_clip;
    vec3 light = vec3(1.0);
#ifndef MCK_SEE_THROUGH
    if (mck_kind == 0) light = texelFetch(Sampler2, UV2 / 16, 0).rgb;
#endif
    mck_color = vec4(mck_tint.rgb * light, mck_tint.a);
    mck_uv = mck_uv_now;
    mck_local = vec2(mck_corner >= 2 ? 1.0 : 0.0, mck_corner == 1 || mck_corner == 2 ? 1.0 : 0.0);
    mck_plane = mck_gui ? mck_pos.xy / mck_unit : (mck_pos + vec3(CameraBlockPos & 1023) - CameraOffset).xz;
    mck_world = mck_pos;
    mck_uv_a = mck_corner == 0 ? vec3(UV0, 1.0) : vec3(0.0);
    mck_uv_b = mck_corner == 2 ? vec3(UV0, 1.0) : vec3(0.0);
    mck_raw = Color;
    mck_fx = ivec4(mck_effect, mck_param, mck_kind, mck_style);
    if (mck_kind < 7) mck_place.y = mck_index;
}
