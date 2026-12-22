#version 330
// Core Shader Kit, minimap and waypoints: shared by both. mck_c = place and size of the art in the font texture.
vec4 mck_art_texel(ivec2 p) { return texelFetch(Sampler0, ivec2(round(mck_c.xy)) + clamp(p, ivec2(0), ivec2(round(mck_c.zw)) - 1), 0); }
vec4 mck_art_at(vec2 p) {
    ivec2 q = ivec2(floor(p));
    return any(lessThan(q, ivec2(0))) || any(greaterThanEqual(q, ivec2(round(mck_c.zw)))) ? vec4(0.0) : mck_art_texel(q);
}

// An arrow head of whole art pixels: q counts from the middle, tip lies `far` pixels away.
vec4 mck_tip(vec2 q, vec2 dir, float far, vec3 tone) {
    float along = dot(q, dir), across = abs(dot(q, vec2(-dir.y, dir.x)));
    float inside = far - along - across;
    if (inside < -1.5 || along < far - 5.5) return vec4(0.0);
    return inside > 0.0 && along > far - 4.5 ? vec4(tone, 1.0) : vec4(0.10, 0.08, 0.12, 1.0);
}
