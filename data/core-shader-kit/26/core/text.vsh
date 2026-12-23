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
#moj_import <mck:text_vertex.glsl>
