#version 330
// Core Shader Kit, wardrobe: the boxes of vanilla armour. px in the 64 x 32 net. Cubes: 0 head, 1 hat, 2 body, 3 arm, 4 leg.
int mck_ward_cube(int part, float x) { return part == 0 ? (x < 32.0 ? 0 : 1) : x < 16.0 ? 4 : x < 40.0 ? 2 : 3; }
// How far the game inflates the box, and how far off the body plain clothes lie.
float mck_ward_grown(int part, int cube) { return cube == 1 ? 1.5 : part == 2 ? (cube == 4 ? 0.4 : 0.5) : cube == 4 ? 0.9 : 1.0; }
float mck_ward_base(int part, int cube) { return mck_ward_grown(part, cube) - float[4](0.45, 0.55, 0.12, 0.35)[clamp(part, 0, 3)]; }
