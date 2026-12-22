package io.github.salyys1.seasons.seasonblades.progress;

import static org.junit.jupiter.api.Assertions.assertEquals;

import io.github.salyys1.seasons.seasonblades.progress.LevelCurve.Progress;
import org.junit.jupiter.api.Test;

class LevelCurveTest {
    private final LevelCurve curve = new LevelCurve(30, 60, 1.5);

    @Test
    void costsGrow() {
        assertEquals(60, curve.toNext(1));
        assertEquals(170, curve.toNext(2));
        assertEquals(1897, curve.toNext(10));
    }

    @Test
    void carriesTheRestOverSeveralLevels() {
        assertEquals(new Progress(1, 59), curve.add(new Progress(1, 0), 59));
        assertEquals(new Progress(2, 0), curve.add(new Progress(1, 59), 1));
        assertEquals(new Progress(3, 20), curve.add(new Progress(1, 0), 60 + 170 + 20));
    }

    @Test
    void stopsAtTheCapWithoutOverflow() {
        assertEquals(new Progress(30, 0), curve.add(new Progress(29, 5), Integer.MAX_VALUE));
        assertEquals(new Progress(30, 0), curve.add(new Progress(30, 0), 100));
    }

    @Test
    void aLowerCapInTheConfigPullsPlayersDown() {
        assertEquals(new Progress(10, 0), new LevelCurve(10, 60, 1.5).add(new Progress(25, 300), 1));
    }
}
