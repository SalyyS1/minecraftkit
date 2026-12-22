#version 330
// Core Shader Kit, clean_sidebar: drops the two dark boxes behind the scoreboard.
layout(std140) uniform DynamicTransforms {
    mat4 ModelViewMat;
    vec4 ColorModulator;
    vec3 ModelOffset;
    mat4 TextureMat;
};

in vec4 mck_color;
in vec2 mck_screen;

out vec4 fragColor;

void main() {
    // The sidebar is the only black box with opacity 30 % or 40 % on the right half of the screen.
    ivec4 c = ivec4(round(mck_color * 255.0));
    bool sidebar = c.rgb == ivec3(0) && (c.a == 76 || c.a == 77 || c.a == 102) && mck_screen.x > 0.55;
    if (sidebar || c.a == 0) discard;
    fragColor = ColorModulator * mck_color;
}
