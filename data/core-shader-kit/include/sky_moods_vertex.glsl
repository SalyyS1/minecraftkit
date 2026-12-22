#version 330
// With a mood the flat sky disc becomes a tent that also covers the strip below the horizon.
vec3 mck_sky_moods_vertex(vec3 at) {
    if (at.y > 0.0 && int(mck_mood_code()) > 0 && dot(at.xz, at.xz) > 1.0) at.y = -160.0;
    return at;
}
