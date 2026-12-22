#version 330
// Core Shader Kit, wardrobe: armour boxes become clothes. Row 0 of the sheet starts with a mark and the number of the part.
// The game draws armour one pixel away from the body. Each face moves inwards, or outwards at its lower edge when the cut is wide there;
// the fragment stage cuts the border that then stands over.
vec4 mck_ward_fetch(ivec2 p) { return texelFetch(Sampler0, p, 0); }
#moj_import <mck:wardrobe.glsl>
#moj_import <mck:entity_wardrobe_boxes.glsl>
void mck_entity_vertex() {
    if (textureSize(Sampler0, 0) != ivec2(256, 240)) return;
    ivec4 mark = ivec4(round(texelFetch(Sampler0, ivec2(0), 0) * 255.0));
    if (mark.rgb != ivec3(77, 67, 75)) return;
    int part = int(round(texelFetch(Sampler0, ivec2(1, 0), 0).r * 255.0));
    ivec3 code = ivec3(round(Color.rgb * 255.0));
    mck_ward = ivec4(code, part + 1);
    // Corners 0 and 3 of a quad are its right edge in the texture. A step to the inside tells the box when two boxes touch in the texture.
    vec2 px = UV0 * vec2(64.0, 32.0);
    int corner = gl_VertexID % 4, cube = mck_ward_cube(part, px.x + (corner == 0 || corner == 3 ? -1.0 : 1.0));
    vec2 room = mck_ward_room(part, cube, code, mck_ward_base(part, cube));
    float off = abs(px.y - (cube < 2 ? 16.0 : 32.0)) < 0.5 ? room.y : room.x;
    mck_at += Normal * (off - mck_ward_grown(part, cube)) * 0.05859;       // 1/16 block, players are drawn at 15/16
}
