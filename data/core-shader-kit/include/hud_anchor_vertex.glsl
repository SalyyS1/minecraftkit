#version 330
// Core Shader Kit, hud_anchor: moves a line of text to a slot on the screen.
// Low digits of the trigger colour: red = text effect, green = slot, blue = where the server sent the line.
void mck_hud_anchor_vertex() {
    if (!mck_gui || mck_index < 0) return;
    ivec3 low = ivec3(round(Color.rgb * 255.0)) & 15;
    vec2 from = vec2(floor(mck_screen.x / 2.0), 0.0);     // where the game puts the middle of the line's top edge
    float scale = 1.0;
    if (low.b == 1) from.y = mck_screen.y - 72.0;                                               // action bar
    else if (low.b == 2) { from.y = floor(mck_screen.y / 2.0) - 40.0; scale = 4.0; }            // title
    else if (low.b == 3) { from.y = floor(mck_screen.y / 2.0) + 10.0; scale = 2.0; }            // subtitle
    else if (low.b == 4) from.y = 3.0;                                                          // boss bars 1 to 4
    else if (low.b >= 6 && low.b <= 8) from.y = 3.0 + 19.0 * float(low.b - 5);
    else if (low.b == 9) from.y = mck_pos.y > mck_screen.y * 0.5 ? mck_screen.y - 72.0 : 3.0 + 19.0 * floor(max(mck_pos.y + 1.0, 0.0) / 19.0);      // either, whatever hangs above
    else return;
    if (low.g >= MCK_SLOT_COUNT) return;
    vec4 slot = MCK_SLOTS[low.g];
    // Corner of the line box that touches the slot: a line is 9 pixels high.
    vec2 to = floor(slot.xy * mck_screen) + slot.zw - vec2(0.0, floor(9.0 * slot.y));
    mck_pos.xy = to + (mck_pos.xy - from) / scale;
    mck_effect = low.r;
    mck_relocated = true;
}
