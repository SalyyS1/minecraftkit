#version 330
// Core Shader Kit, wardrobe: one sheet holds every cut, the 24 bits of the colour choose what is worn. Shared by the figure in the menu
// and the clothes in the world, so both always show the same. The including file defines vec4 mck_ward_fetch(ivec2 pixel).
//   part 0 head   skin, hair | hair colour, eyes | hat, hat colour      part 1 chest   skin, top | colour, second colour
//   part 2 legs   skin, trousers | colour, second colour                (4 bits each)
//   part 3 feet   second colour of the trousers, shoes | colour, second colour | trousers, their colour: a long skirt hangs over the shoes
// Pixels of the sheet: red = 1 skin, 2 colour, 3 second colour, 4 fixed, 5 eyes; green = step or number. Colour tables stand in rows 0 to 15.
vec4 mck_ward_layer(ivec2 at, int skin, int main_, int first, int second, int eyes) {
    vec4 t = mck_ward_fetch(at);
    if (t.a < 0.5) return vec4(0.0);
    ivec2 k = ivec2(round(t.rg * 255.0));
    ivec2 from = k.r == 1 ? ivec2(8 + k.g, skin) : k.r == 2 ? ivec2(first + k.g, main_) : k.r == 3 ? ivec2(16 + k.g, second) : k.r == 5 ? ivec2(32 + k.g, eyes) : ivec2(40 + k.g % 16, k.g / 16);
    return vec4(mck_ward_fetch(from).rgb, 1.0);
}
// How far the faces of a box stand off the body, in pixels: x at the upper edge, y at the lower one. base: the usual distance. The sheet
// has eight columns of numbers beside the colour tables, one row per cut: hat, loose hair, body and sleeve of a top, waist and leg of
// trousers, shoes, long skirt. So a sleeve, a skirt or the brim of a hat grows wider downwards.
ivec4 mck_ward_flare(int column, int cut) { return ivec4(round(mck_ward_fetch(ivec2(56 + column, cut)) * 255.0)); }
bool mck_ward_long(ivec3 code) { return (code.b >> 4) > 0 && mck_ward_flare(7, code.b >> 4).b > 0; }
vec2 mck_ward_room(int part, int cube, ivec3 code, float base) {
    int b = code.r & 15, e = code.b >> 4;
    ivec4 f = part == 0 ? (cube == 0 ? ivec4(50, 50, 0, 0) : e > 0 ? mck_ward_flare(0, e) : mck_ward_flare(1, b)) : part == 1 ? mck_ward_flare(cube == 2 ? 2 : 3, b)
        : part == 2 ? mck_ward_flare(cube == 2 ? 4 : 5, b) : mck_ward_long(code) ? mck_ward_flare(7, e) : mck_ward_flare(6, b);
    return base + vec2(f.xy) / 25.0 - 2.0;
}
// cube: 0 head, 1 hat, 2 body, 3 arm, 4 leg. px: pixel in the net of this cube.
vec4 mck_ward_color(int part, int cube, ivec2 px, ivec3 code) {
    int a = code.r >> 4, b = code.r & 15, c = code.g >> 4, d = code.g & 15, e = code.b >> 4, f = code.b & 15;
    vec4 color = vec4(0.0);
    if (part == 0) {
        if (cube == 1) {
            if (e > 0) color = mck_ward_layer(ivec2(32 * (e & 7), 96 + 16 * (e >> 3)) + px, a, f, 16, f, 0);
            if (color.a < 0.5 && b > 0 && (e == 0 || mck_ward_flare(0, e).y < 100)) color = mck_ward_layer(ivec2(32 * (b & 7), 64 + 16 * (b >> 3)) + px, a, c, 24, c, 0);
            return color;
        }
        if (b > 0) color = mck_ward_layer(ivec2(32 * (b & 7), 32 + 16 * (b >> 3)) + px, a, c, 24, c, 0);
        if (color.a < 0.5 && a > 0) {
            ivec2 eye = px - 8;
            if (all(greaterThanEqual(eye, ivec2(0))) && all(lessThan(eye, ivec2(8)))) color = mck_ward_layer(ivec2(32, 16) + eye, a, c, 24, c, d);
            if (color.a < 0.5) color = mck_ward_layer(ivec2(0, 16) + px, a, c, 24, c, d);
        }
        return color;
    }
    int limb = cube == 2 ? 0 : 24;
    if (part == 3) {
        if (mck_ward_long(code)) color = mck_ward_layer(ivec2(40 * (e % 6) + 24, 176 + 16 * (e / 6)) + px, 0, f, 16, a, 0);
        return color.a < 0.5 && b > 0 ? mck_ward_layer(ivec2(16 * b, 224) + px, 0, c, 16, d, 0) : color;
    }
    if (b > 0) color = mck_ward_layer(ivec2(40 * (b % 6) + limb, (part == 1 ? 128 : 176) + 16 * (b / 6)) + px, a, c, 16, d, 0);
    if (color.a < 0.5 && a > 0 && (part == 1 || cube == 4)) color = mck_ward_layer(ivec2(cube == 4 ? 88 : 48 + limb, 16) + px, a, 0, 16, 0, 0);
    return color;
}
