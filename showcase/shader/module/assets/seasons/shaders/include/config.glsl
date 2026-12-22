#version 330
// Season Shaders: everything a server owner may want to tune.
// 0.0 turns an effect off. Change a value, press F3+T, look again.
#define SEASONS_WIND 1.0        // plants and leaves
#define SEASONS_WAVES 1.0       // height of the water waves
#define SEASONS_WATER_LIGHT 1.0 // light lines and glints on water
#define SEASONS_GRADE 1.0       // season colours on terrain
#define SEASONS_SKY 1.0         // season sky, twinkling stars, aurora
#define SEASONS_SNOW_GLINT 1.0  // sparkle on snow in winter

// Alpha of the water texture, 0-255. Vanilla water is 180 everywhere and no
// other vanilla translucent block uses it. Change it for packs that repaint water.
#define SEASONS_WATER_ALPHA 180.0
