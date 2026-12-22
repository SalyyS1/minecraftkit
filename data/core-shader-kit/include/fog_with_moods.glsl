#version 330
// Core Shader Kit, sky_moods: stands in for the game's fog.glsl, so everything fades to the colour of the mood.
// The uniform block and the function names are the game's interface; without a mood the result is the same.
layout(std140) uniform Fog {
    vec4 FogColor;
    float FogEnvironmentalStart;
    float FogEnvironmentalEnd;
    float FogRenderDistanceStart;
    float FogRenderDistanceEnd;
    float FogSkyEnd;
    float FogCloudsEnd;
};
#moj_import <mck:mood_signal.glsl>
#moj_import <mck:mood_colors.glsl>

float linear_fog_value(float dist, float from, float to) {
    return dist <= from ? 0.0 : dist >= to ? 1.0 : (dist - from) / (to - from);
}
float total_fog_value(float ball, float tube, float envFrom, float envTo, float farFrom, float farTo) {
    float near = linear_fog_value(ball, envFrom, envTo);
    float far = linear_fog_value(tube, farFrom, farTo);
    return max(near, far);
}
vec4 apply_fog(vec4 color, float ball, float tube, float envFrom, float envTo, float farFrom, float farTo, vec4 fog) {
    int mood = int(mck_mood_code());
    vec3 target = mood > 0 ? mck_mood_fog(mood) : fog.rgb;
    return vec4(mix(color.rgb, target, fog.a * total_fog_value(ball, tube, envFrom, envTo, farFrom, farTo)), color.a);
}
float fog_spherical_distance(vec3 p) { return length(p); }
float fog_cylindrical_distance(vec3 p) { return max(abs(p.y), length(p.xz)); }
