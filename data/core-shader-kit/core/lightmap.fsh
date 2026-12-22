#version 330
// Core Shader Kit, arena_light: the light table of the whole world (16 x 16 pixels, block light by sky light).
// While a boss bar with the DARKEN_SCREEN flag is shown, the light slides to the arena colour.
// The uniform block is the game's interface, the steps give the same light as the game when the flag is off.
#moj_import <mck:arena_light.glsl>

layout(std140) uniform LightmapInfo {
    float AmbientLightFactor;
    float SkyFactor;
    float BlockFactor;
    float NightVisionFactor;
    float DarknessScale;
    float DarkenWorldFactor;
    float BrightnessFactor;
    vec3 SkyLightColor;
    vec3 AmbientColor;
} info;

in vec2 texCoord;
out vec4 fragColor;

float curve(float level) { return level / (4.0 - 3.0 * level); }

void main() {
    vec2 level = floor(texCoord * 16.0) / 15.0;                 // x block light, y sky light
    float torch = curve(level.x) * info.BlockFactor;
    float sky = curve(level.y) * info.SkyFactor;

    vec3 light = torch * vec3(1.0, (torch * 0.6 + 0.4) * 0.6 + 0.4, torch * torch * 0.6 + 0.4);
    light = mix(light, info.AmbientColor, info.AmbientLightFactor);
    light = mix(light + info.SkyLightColor * sky, vec3(0.75), 0.04);

    float arena = info.DarkenWorldFactor;
    if (arena > 0.0) {
        float level_ = dot(light, vec3(0.30, 0.55, 0.15));
        vec3 warm = light * vec3(1.0, 0.92, 0.85);               // torches stay readable
        vec3 mood = MCK_ARENA_COLOR * (0.10 + 0.95 * level_);
        light = mix(light, mix(mood, warm, 0.55 * clamp(torch - sky, 0.0, 1.0)), arena);
    }

    if (info.NightVisionFactor > 0.0) {
        float top = max(light.r, max(light.g, light.b));
        if (top < 1.0) light = mix(light, light / top, info.NightVisionFactor);
    }
    if (info.AmbientLightFactor == 0.0) light -= info.DarknessScale;
    light = clamp(light, 0.0, 1.0);

    // Brightness option: lift the darker colours, keep the hue.
    float top = max(light.r, max(light.g, light.b));
    float rest = (1.0 - top) * (1.0 - top);
    vec3 lifted = top > 0.0 ? light * ((1.0 - rest * rest) / top) : light;
    light = mix(mix(light, lifted, info.BrightnessFactor), vec3(0.75), 0.04);
    fragColor = vec4(light, 1.0);
}
