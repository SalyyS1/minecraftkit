#version 330
layout(std140) uniform Lighting { vec3 Light0_Direction; vec3 Light1_Direction; };
vec2 minecraft_compute_light(vec3 a, vec3 b, vec3 n) { return vec2(dot(a, n), dot(b, n)); }
vec4 minecraft_mix_light_separate(vec2 l, vec4 c) { return vec4(c.rgb * clamp(0.4 + 0.6 * (max(l.x, 0.0) + max(l.y, 0.0)), 0.0, 1.0), c.a); }
vec4 minecraft_mix_light(vec3 a, vec3 b, vec3 n, vec4 c) { return minecraft_mix_light_separate(minecraft_compute_light(a, b, n), c); }
