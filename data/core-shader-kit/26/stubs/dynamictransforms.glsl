// Core Shader Kit: offline stand-in, 26.3 and later. The order of the fields is the game's interface.
layout(std140) uniform DynamicTransforms { mat4 ModelViewMat; mat4 TextureMat; vec4 ColorModulator; vec3 ModelOffset; };
