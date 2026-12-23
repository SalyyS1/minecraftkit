#version 330
#extension GL_ARB_separate_shader_objects : require
// Core Shader Kit, screen effects: copies one picture into another.
uniform sampler2D InSampler;
layout(location = 0) in vec2 texCoord;
layout(location = 0) out vec4 fragColor;

void main() { fragColor = texture(InSampler, texCoord); }
