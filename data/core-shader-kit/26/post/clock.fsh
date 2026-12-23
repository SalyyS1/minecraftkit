#version 330
#extension GL_ARB_separate_shader_objects : require
// Core Shader Kit, screen effects: a picture of one pixel remembers when the effect began. The game empties it when the effect is taken away.
// Red, green, blue: the time of the world at that moment. Alpha: 0 nothing yet, half = coming in, 1 = done, so nothing starts again when that time wraps after 20 minutes.
#include <minecraft:globals.glsl>
uniform sampler2D StartSampler;
layout(std140) uniform Effect { vec4 Tint; float Strength; float Seconds; float Way; };
layout(location = 0) in vec2 texCoord;
layout(location = 0) out vec4 fragColor;

void main() {
    vec4 was = texelFetch(StartSampler, ivec2(0), 0);
    int now = int(floor(GameTime * 16777216.0)) & 16777215;
    if (was.a < 0.25) { fragColor = vec4(vec3(now >> 16, now >> 8 & 255, now & 255), 128.0) / 255.0; return; }
    vec3 bytes = floor(was.rgb * 255.0 + 0.5);
    float began = dot(bytes, vec3(65536.0, 256.0, 1.0)) / 16777216.0;
    fragColor = vec4(was.rgb, was.a > 0.75 || fract(GameTime - began) * 1200.0 > Seconds ? 1.0 : was.a);
}
