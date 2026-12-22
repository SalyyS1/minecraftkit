package io.github.salyys1.seasons.lens;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;

class ShownBlocksTest {

    private final ShownBlocks<String> shown = new ShownBlocks<>();

    @Test
    void undoGivesBackTheExactPosition() {
        shown.put(-17, -60, 33, "snow");
        long key = ShownBlocks.chunkKey(-2, 2);
        assertEquals(List.of(new Change(-17, -60, 33, null)), shown.undo(key));
        assertEquals("snow", shown.get(-17, -60, 33));
    }

    @Test
    void forgettingAChunkLeavesTheOthers() {
        shown.put(0, 64, 0, "a");
        shown.put(16, 64, 0, "b");
        shown.forgetChunk(ShownBlocks.chunkKey(0, 0));
        assertNull(shown.get(0, 64, 0));
        assertEquals(1, shown.size());
    }

    @Test
    void emptyChunksDisappear() {
        shown.put(5, 70, 5, "a");
        shown.remove(5, 70, 5);
        shown.remove(5, 70, 5);
        assertTrue(shown.chunkKeys().isEmpty());
    }
}
