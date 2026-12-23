package io.github.salyys1.seasons.seasonquests.arena;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.github.salyys1.seasons.seasonquests.arena.EventRun.Phase;
import org.junit.jupiter.api.Test;

class EventRunTest {
    private final EventRun run = new EventRun(new EventRun.Settings(3, 2, 2, 5, 60));

    /** Ticks until a new phase starts. */
    private Phase untilNext(int players, int enemies) {
        for (int second = 0; second < 1_000; second++) {
            Phase started = run.tick(players, enemies);
            if (started != null) {
                return started;
            }
        }
        throw new AssertionError("stuck in " + run.getPhase());
    }

    @Test
    void aGoodGroupWins() {
        assertNull(run.tick(2, 0));
        assertNull(run.tick(2, 0));
        assertEquals(Phase.WAVE, run.tick(2, 0));
        assertEquals(1, run.getWave());
        assertNull(run.tick(2, 4));
        assertEquals(Phase.BREAK, run.tick(2, 0));
        assertEquals(Phase.WAVE, untilNext(2, 0));
        assertEquals(2, run.getWave());
        assertEquals(Phase.BREAK, untilNext(2, 0));
        assertEquals(Phase.BOSS, untilNext(2, 0));
        assertNull(run.tick(2, 1));
        assertEquals(Phase.WON, run.tick(2, 0));
    }

    @Test
    void anEmptyArenaLoses() {
        untilNext(1, 0);
        for (int second = 0; second < 4; second++) {
            assertNull(run.tick(0, 3));
        }
        assertNull(run.tick(1, 3), "somebody came back in time");
        assertEquals(Phase.LOST, untilNext(0, 3));
    }

    @Test
    void timeRunsOut() {
        untilNext(1, 0);
        assertEquals(Phase.LOST, untilNext(1, 1));
    }

    @Test
    void nothingHappensAfterTheEnd() {
        untilNext(1, 0);
        untilNext(0, 1);
        assertTrue(run.isOver());
        assertNull(run.tick(1, 0));
        assertEquals(Phase.LOST, run.getPhase());
    }
}
