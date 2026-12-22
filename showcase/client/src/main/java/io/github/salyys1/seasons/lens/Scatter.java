package io.github.salyys1.seasons.lens;

/** Position-based randomness: the same block gets the same value for every player and every scan. */
final class Scatter {

    private Scatter() {
    }

    /** Even random value from 0 to 1 for one block. */
    static double dice(int x, int y, int z) {
        long h = x * 0x9E3779B97F4A7C15L ^ y * 0xC2B2AE3D27D4EB4FL ^ z * 0x165667B19E3779F9L;
        h = (h ^ h >>> 32) * 0xD6E8FEB86659FD93L;
        h = (h ^ h >>> 32) * 0xD6E8FEB86659FD93L;
        return (h >>> 11) * 0x1.0p-53;
    }

    /** Smooth value from 0 to 1 that forms patches about {@code size} blocks wide. */
    static double patch(double x, double z, int size) {
        double gx = x / size;
        double gz = z / size;
        int x0 = (int) Math.floor(gx);
        int z0 = (int) Math.floor(gz);
        double fx = ease(gx - x0);
        double fz = ease(gz - z0);
        double north = mix(dice(x0, size, z0), dice(x0 + 1, size, z0), fx);
        double south = mix(dice(x0, size, z0 + 1), dice(x0 + 1, size, z0 + 1), fx);
        return mix(north, south, fz);
    }

    private static double ease(double t) {
        return t * t * (3 - 2 * t);
    }

    private static double mix(double a, double b, double t) {
        return a + (b - a) * t;
    }
}
