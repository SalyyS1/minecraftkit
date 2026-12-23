#version 330
// Core Shader Kit, arena_light, 26.3 and later: the light table of the whole world (16 x 16 pixels, block light by sky light).
// While a boss bar with the DARKEN_SCREEN flag is shown, the light slides to the arena colour.
// The uniform block is the game's interface, the steps give the same light as the game when the flag is off.
#moj_import <mck:arena_light.glsl>

layout(std140) uniform LightmapInfo {
    float SkyFactor;
    float BlockFactor;
    float NightVisionFactor;
    float DarknessScale;
    float BossOverlayWorldDarkeningFactor;
    float BrightnessFactor;
    vec3 BlockLightTint;
    vec3 SkyLightColor;
    vec3 AmbientColor;
    vec3 NightVisionColor;
} info;

in vec2 texCoord;
out vec4 fragColor;

float curve(float level) { return level / (4.0 - 3.0 * level); }

void main() {
    vec2 level = floor(texCoord * 16.0) / 15.0;                 // x block light, y sky light
    float torch = curve(level.x) * info.BlockFactor, sky = curve(level.y) * info.SkyFactor;

    float white = 2.0 * level.x - 1.0;                          // torch light is tinted in the middle and white near the lamp
    vec3 light = max(info.AmbientColor, info.NightVisionColor * info.NightVisionFactor);
    light += info.SkyLightColor * sky + mix(info.BlockLightTint, vec3(1.0), 0.9 * white * white) * torch;

    float arena = info.BossOverlayWorldDarkeningFactor;
    if (arena > 0.0) {
        float level_ = dot(light, vec3(0.30, 0.55, 0.15));
        vec3 warm = light * vec3(1.0, 0.92, 0.85);               // torches stay readable
        vec3 mood = MCK_ARENA_COLOR * (0.10 + 0.95 * level_);
        light = mix(light, mix(mood, warm, 0.55 * clamp(torch - sky, 0.0, 1.0)), arena);
    }
    light = clamp(light - info.DarknessScale, 0.0, 1.0);

    // Brightness option: lift the darker colours, keep the hue.
    float top = max(light.r, max(light.g, light.b));
    float rest = (1.0 - top) * (1.0 - top);
    vec3 lifted = top > 0.0 ? light * ((1.0 - rest * rest) / top) : light;
    fragColor = vec4(mix(light, lifted, info.BrightnessFactor), 1.0);
}
