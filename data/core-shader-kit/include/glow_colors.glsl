#version 330
// Core Shader Kit, glow_colors: turns two team colours nobody can see well into animated ones.
vec3 mck_glow_color(vec3 color) {
    ivec3 c = ivec3(round(color * 255.0));
    if (c == ivec3(0)) return mck_soft_hue((gl_FragCoord.x + gl_FragCoord.y) / 420.0 - mck_cycle(360.0));        // black: rainbow
    if (c == ivec3(0, 0, 170)) return mix(vec3(0.30, 0.55, 1.0), vec3(0.85, 0.95, 1.0), 0.5 + 0.5 * mck_wave(900.0, gl_FragCoord.y / 160.0));   // dark blue: electric
    if (c == ivec3(85)) return mix(vec3(1.0, 0.25, 0.08), vec3(1.0, 0.85, 0.30), mck_fbm(gl_FragCoord.xy * vec2(0.035, 0.02) - vec2(0.0, mck_cycle(12.0) * 512.0)));   // dark gray: ember
    return color;
}
