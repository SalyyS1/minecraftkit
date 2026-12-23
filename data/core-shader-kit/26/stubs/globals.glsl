// Core Shader Kit: offline stand-in, 26.3 and later. The order of the fields is the game's interface.
layout(std140) uniform Globals { ivec3 CameraBlockPos; float GlintAlpha; vec3 CameraOffset; float GameTime; vec2 ScreenSize; int MenuBlurRadius; int UseRgss; };
