// Core Shader Kit: offline stand-in. Light values run 0..240 in steps of 16; on the screen the table is a single white pixel.
vec4 sample_lightmap(sampler2D table, ivec2 light) { return texture(table, clamp(vec2(light) / 256.0 + 0.03125, vec2(0.03125), vec2(0.96875))); }
