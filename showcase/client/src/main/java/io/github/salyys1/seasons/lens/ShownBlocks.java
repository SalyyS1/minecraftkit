package io.github.salyys1.seasons.lens;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Remembers which blocks one client currently shows wrongly, grouped by chunk.
 * Everything in here must be shown again as it really is, or forgotten when the client drops the chunk.
 *
 * @param <T> what is remembered per block
 */
final class ShownBlocks<T> {

    private final Map<Long, Map<Integer, T>> chunks = new HashMap<>();

    /** Same layout as {@code Chunk.getChunkKey()}. */
    static long chunkKey(int chunkX, int chunkZ) {
        return chunkX & 0xFFFFFFFFL | (long) chunkZ << 32;
    }

    private static int blockKey(int x, int y, int z) {
        return (y + 2048) << 8 | (z & 15) << 4 | x & 15;
    }

    void put(int x, int y, int z, T value) {
        chunks.computeIfAbsent(chunkKey(x >> 4, z >> 4), key -> new HashMap<>()).put(blockKey(x, y, z), value);
    }

    T get(int x, int y, int z) {
        return chunks.getOrDefault(chunkKey(x >> 4, z >> 4), Map.of()).get(blockKey(x, y, z));
    }

    void remove(int x, int y, int z) {
        long key = chunkKey(x >> 4, z >> 4);
        Map<Integer, T> blocks = chunks.get(key);
        if (blocks != null && blocks.remove(blockKey(x, y, z)) != null && blocks.isEmpty()) {
            chunks.remove(key);
        }
    }

    void forgetChunk(long chunkKey) {
        chunks.remove(chunkKey);
    }

    Set<Long> chunkKeys() {
        return Set.copyOf(chunks.keySet());
    }

    /** Changes that show the real block again, for one chunk. */
    List<Change> undo(long chunkKey) {
        int baseX = (int) chunkKey * 16;
        int baseZ = (int) (chunkKey >> 32) * 16;
        List<Change> changes = new ArrayList<>();
        for (int key : chunks.getOrDefault(chunkKey, Map.of()).keySet()) {
            changes.add(new Change(baseX + (key & 15), (key >> 8) - 2048, baseZ + (key >> 4 & 15), null));
        }
        return changes;
    }

    int size() {
        return chunks.values().stream().mapToInt(Map::size).sum();
    }
}
