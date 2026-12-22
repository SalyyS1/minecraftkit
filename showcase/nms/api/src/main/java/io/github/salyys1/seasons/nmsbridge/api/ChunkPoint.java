package io.github.salyys1.seasons.nmsbridge.api;

/** Chunk coordinates. */
public record ChunkPoint(int x, int z) {

    /** Reads the layout of {@code Chunk.getChunkKey()}. */
    public static ChunkPoint ofKey(long key) {
        return new ChunkPoint((int) key, (int) (key >> 32));
    }

    public double distanceTo(double blockX, double blockZ) {
        return Math.hypot(x * 16 + 8 - blockX, z * 16 + 8 - blockZ);
    }
}
