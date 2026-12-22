package io.github.salyys1.seasons.nmsbridge;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.github.salyys1.seasons.nmsbridge.api.ChunkPoint;
import java.util.List;
import org.junit.jupiter.api.Test;

class ChunkWaveTest {

    private static final ChunkPoint HERE = new ChunkPoint(0, 0);
    private static final ChunkPoint NEXT = new ChunkPoint(1, 0);
    private static final ChunkPoint FAR = new ChunkPoint(-6, 3);

    @Test
    void nearChunksComeFirst() {
        ChunkWave wave = new ChunkWave(8, 8, List.of(FAR, NEXT, HERE));
        assertEquals(List.of(HERE, NEXT), wave.next(2));
        assertEquals(List.of(FAR), wave.next(2));
        assertTrue(wave.isEmpty());
    }

    @Test
    void aChunkWaitsOnlyOnce() {
        ChunkWave wave = new ChunkWave(8, 8, List.of(HERE));
        wave.add(HERE);
        wave.add(NEXT);
        wave.drop(NEXT);
        assertEquals(List.of(HERE), wave.next(9));
    }

    @Test
    void chunkKeysKeepNegativeCoordinates() {
        long key = -6 & 0xFFFFFFFFL | 3L << 32;
        assertEquals(FAR, ChunkPoint.ofKey(key));
    }
}
