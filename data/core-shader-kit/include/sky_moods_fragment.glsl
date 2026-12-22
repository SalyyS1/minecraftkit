#version 330
vec3 mck_sky_moods(vec3 color, vec3 dir) {
    int mood = int(mck_mood_code());
    return mood == 0 ? color : mck_mood_dome(mood, dir);
}
