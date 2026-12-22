#version 330
// Core Shader Kit, wardrobe: armour boxes become clothes. Row 0 of the sheet starts with a mark and the number of the part.
// The game draws armour one pixel away from the body. Each face moves inwards; the fragment stage cuts the border that then stands over.
const float MCK_WARD_IN[4] = float[4](0.45, 0.55, 0.12, 0.35);
void mck_entity_vertex() {
    if (textureSize(Sampler0, 0) != ivec2(256, 176)) return;
    ivec4 mark = ivec4(round(texelFetch(Sampler0, ivec2(0), 0) * 255.0));
    if (mark.rgb != ivec3(77, 67, 75)) return;
    int part = int(round(texelFetch(Sampler0, ivec2(1, 0), 0).r * 255.0));
    mck_ward = ivec4(ivec3(round(Color.rgb * 255.0)), part + 1);
    mck_at -= Normal * MCK_WARD_IN[clamp(part, 0, 3)] * 0.05859;           // 1/16 block, players are drawn at 15/16
}
