#version 330
// Core Shader Kit, clean_sidebar: plain rectangles of the GUI. The game loads this file very early,
// so it has no imports; the two uniform blocks are the game's interface.
layout(std140) uniform DynamicTransforms {
    mat4 ModelViewMat;
    vec4 ColorModulator;
    vec3 ModelOffset;
    mat4 TextureMat;
};
layout(std140) uniform Projection {
    mat4 ProjMat;
};

in vec3 Position;
in vec4 Color;

out vec4 mck_color;
out vec2 mck_screen;     // 0..1 across the screen

void main() {
    mck_color = Color;
    gl_Position = ProjMat * (ModelViewMat * vec4(Position, 1.0));
    mck_screen = gl_Position.xy * vec2(0.5, -0.5) / gl_Position.w + 0.5;
}
