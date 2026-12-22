#version 330
// Core Shader Kit: horizon colour of every mood.
// Colour that distant things fade to. Kept in one place so that sky and terrain meet without a seam.
vec3 mck_mood_fog(int mood) {
    if (mood == 1) return vec3(0.30, 0.04, 0.06);
    if (mood == 2) return vec3(0.06, 0.02, 0.11);
    if (mood == 3) return vec3(0.30, 0.34, 0.38);
    if (mood == 4) return vec3(0.62, 0.22, 0.07);
    if (mood == 5) return vec3(0.04, 0.11, 0.18);
    return vec3(0.96, 0.68, 0.44);
}
