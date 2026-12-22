package io.github.salyys1.seasons.lens;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;

class WipeTest {

    private static final double FAR = Double.MAX_VALUE;

    @Test
    void releasesNearBlocksFirst() {
        Wipe wipe = new Wipe(0, 0, 2);
        wipe.add(List.of(at(5), at(0), at(3)));
        assertEquals(List.of(at(0)), wipe.advance(FAR, 100));
        assertEquals(List.of(at(3)), wipe.advance(FAR, 100));
        assertEquals(List.of(at(5)), wipe.advance(FAR, 100));
        assertTrue(wipe.isEmpty());
    }

    @Test
    void budgetDelaysButNeverLosesChanges() {
        Wipe wipe = new Wipe(0, 0, 1000);
        wipe.add(IntStream.range(0, 250).mapToObj(WipeTest::at).toList());
        assertEquals(100, wipe.advance(FAR, 100).size());
        assertEquals(100, wipe.advance(FAR, 100).size());
        assertEquals(50, wipe.advance(FAR, 100).size());
    }

    @Test
    void waitsForChunksThatAreNotScannedYet() {
        Wipe wipe = new Wipe(0, 0, 10);
        wipe.add(List.of(at(8)));
        assertTrue(wipe.advance(4, 100).isEmpty());
        assertEquals(List.of(at(8)), wipe.advance(FAR, 100));
    }

    @Test
    void lateChunkInsideTheCircleComesAtOnce() {
        Wipe wipe = new Wipe(0, 0, 50);
        wipe.advance(FAR, 100);
        wipe.add(List.of(at(20)));
        assertEquals(List.of(at(20)), wipe.advance(0, 100));
    }

    @Test
    void droppedChunkIsForgotten() {
        Wipe wipe = new Wipe(0, 0, 1000);
        wipe.add(List.of(at(3), at(20), at(-3)));
        wipe.dropChunk(-1, 0);
        assertEquals(List.of(at(3), at(20)), wipe.advance(FAR, 100));
    }

    @Test
    void measuresToTheNearestEdgeOfAChunk() {
        Wipe wipe = new Wipe(8, 8, 1);
        assertEquals(0, wipe.distanceToChunk(0, 0));
        assertEquals(8, wipe.distanceToChunk(1, 0));
        assertEquals(24, wipe.distanceToChunk(-2, 0));
    }

    private static Change at(int x) {
        return new Change(x, 64, 0, "snow[layers=1]");
    }
}
