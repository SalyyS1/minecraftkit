package io.github.salyys1.seasons.lens;

/**
 * One planned block change for one viewer.
 *
 * @param fake block data to show, or null to show the real block again
 */
record Change(int x, int y, int z, String fake) {

    /** Position in one number, to compare changes without looking at the block. */
    long packed() {
        return (long) x << 38 | (z & 0x3FFFFFFL) << 12 | y & 0xFFFL;
    }

    double distanceTo(double originX, double originZ) {
        return Math.hypot(x + 0.5 - originX, z + 0.5 - originZ);
    }
}
