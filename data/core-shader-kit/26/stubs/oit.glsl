// Core Shader Kit: offline stand-in for the passes of "Improved Transparency": the samplers and outputs of every pass and the two functions a program calls.
// What the game computes in them is left out, so this file is for compiling only.
#ifdef OIT
#if !defined(OIT_DEPTH_BOUNDS)
#if MCK_GAME < 2604
uniform sampler2D DepthBoundsSampler;
#else
layout(input_attachment_index = 0) uniform subpassInput DepthBoundsSampler;
#endif
#endif
#ifdef OIT_DEPTH_BOUNDS
layout(location = 0) out vec4 fragColor;
#elif defined(OIT_TRANSMITTANCE)
#if MCK_GAME < 2604
layout(location = 0) out vec4 coeff[OIT_COEFF_ATTACHMENT_COUNT];
#else
layout(location = 0) out vec4 coeff[OIT_TRANSMITTANCE_TARGET_COUNT];
#endif
#elif MCK_GAME < 2604
uniform sampler2D Coeff0;
uniform sampler2D Coeff1;
#else
layout(input_attachment_index = 2) uniform subpassInput Bins0;
layout(input_attachment_index = 3) uniform subpassInput Bins1;
#endif
#endif
void executeAlphaOnlyPhase(float depth, float alpha) {
#ifdef OIT_DEPTH_BOUNDS
    if (alpha < 0.01) discard;
    fragColor = vec4(-depth, depth, depth, alpha);
#elif defined(OIT_ADDITIVE)
    discard;
#elif defined(OIT_TRANSMITTANCE)
#if MCK_GAME < 2604
    float near = texelFetch(DepthBoundsSampler, ivec2(gl_FragCoord.xy), 0).r;
#else
    float near = subpassLoad(DepthBoundsSampler).r;
#endif
    for (int i = 0; i < coeff.length(); i++) coeff[i] = vec4(depth - near, alpha, 0.0, 0.0);
#endif
}
#ifdef OIT_ACCUMULATE
vec4 sampleColorForAccumulation(vec4 color) {
#if MCK_GAME < 2604
    float left = texelFetch(DepthBoundsSampler, ivec2(gl_FragCoord.xy), 0).r + texelFetch(Coeff0, ivec2(gl_FragCoord.xy), 0).r + texelFetch(Coeff1, ivec2(gl_FragCoord.xy), 0).r;
#else
    float left = subpassLoad(DepthBoundsSampler).r + subpassLoad(Bins0).r + subpassLoad(Bins1).r;
#endif
    return vec4(color.rgb * color.a, color.a) * left;
}
#endif
