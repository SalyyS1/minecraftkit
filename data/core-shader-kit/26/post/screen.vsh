#version 330
#extension GL_ARB_separate_shader_objects : require
// Core Shader Kit, screen effects: one triangle that covers the screen. The game's own file has another name in every version, so the kit brings this one.
layout(location = 0) out vec2 texCoord;

void main() {
    texCoord = vec2(gl_VertexIndex == 1 ? 2.0 : 0.0, gl_VertexIndex == 2 ? 2.0 : 0.0);
    gl_Position = vec4(texCoord * 2.0 - 1.0, 0.0, 1.0);
}
