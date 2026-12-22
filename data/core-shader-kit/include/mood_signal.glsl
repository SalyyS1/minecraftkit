#version 330
// Core Shader Kit, sky_moods: how the server says which mood it wants. Needs the Fog uniform block.
// Mood n (1..6) comes from one of two signals:
//   dimension or biome attribute visual/fog_end_distance = 1152 + 16 * n with visual/fog_start_distance = 0
//   a boss bar with the CREATE_WORLD_FOG flag, per player and at any time: mood MCK_BOSS_MOOD.
//   The game then stops drawing its sky, so this one only colours the fog; use sky_display for the sky.
float mck_mood_code() {
    float start = FogEnvironmentalStart, end = FogEnvironmentalEnd;
    if (abs(end - 96.0) < 0.01 && FogSkyEnd == end && FogCloudsEnd == end && start > -0.5) return float(MCK_BOSS_MOOD);
    if (FogSkyEnd == end && FogCloudsEnd == end) return 0.0;           // under water, in lava, blind
    float code = (5.0 * end - 8.0 * start - 5760.0) / 80.0;            // rain cancels out
    return code > 0.5 && code < 6.5 ? round(code) : 0.0;
}
