#version 330
// Core Shader Kit, 26.3 and later: one program draws every text; shader_port.py writes the number of the game in front.
// Text on the screen and text seen through walls has neither light nor fog there.
#if MCK_GAME < 2604
#if defined(IS_GUI) || defined(IS_SEE_THROUGH)
#define MCK_SEE_THROUGH
#endif
#elif !defined(AFFECTED_BY_FOG_AND_LIGHT)
#define MCK_SEE_THROUGH
#endif
#ifdef IS_GRAYSCALE
#define MCK_INTENSITY
#endif
// Every variant holds only the glyphs it can meet, or the graphics driver works for minutes at the start of the game.
// 26.4 no longer says whether a text without light is on the screen or seen through a wall, so that variant holds both.
#ifdef IS_GUI
#define MCK_ONLY_SCREEN
#elif MCK_GAME < 2604 || defined(AFFECTED_BY_FOG_AND_LIGHT)
#define MCK_ONLY_WORLD
#endif
#ifdef MCK_SEE_THROUGH
#define MCK_NO_LIGHT
#endif
#moj_import <mck:text_fragment.glsl>
