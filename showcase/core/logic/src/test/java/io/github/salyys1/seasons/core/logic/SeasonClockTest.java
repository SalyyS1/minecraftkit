package io.github.salyys1.seasons.core.logic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Duration;
import org.junit.jupiter.api.Test;

class SeasonClockTest {

    private static final long START = 1_000_000;
    private final SeasonClock clock = new SeasonClock(START, 60_000);

    @Test
    void walksThroughTheYearAndStartsAgain() {
        assertEquals(Season.SPRING, clock.at(START).season());
        assertEquals(Season.SUMMER, clock.at(START + 60_000).season());
        assertEquals(Season.WINTER, clock.at(START + 239_999).season());
        assertEquals(Season.SPRING, clock.at(START + 240_000).season());
    }

    @Test
    void worksBeforeTheYearStart() {
        assertEquals(Season.WINTER, clock.at(START - 1).season());
    }

    @Test
    void reportsProgressAndTimeLeft() {
        SeasonClock.Moment moment = clock.at(START + 15_000);
        assertEquals(0.25f, moment.progress());
        assertEquals(Duration.ofSeconds(45), moment.left());
        assertEquals("Spring, 0:45 until Summer", moment.describe());
    }

    @Test
    void longSeasonsShowHours() {
        assertEquals("Spring, 2:00:00 until Summer", new SeasonClock(0, 7_200_000).at(0).describe());
    }

    @Test
    void jumpingStartsTheChosenSeason() {
        SeasonClock.Moment moment = clock.startingWith(Season.WINTER, 5_000).at(5_000);
        assertEquals(Season.WINTER, moment.season());
        assertEquals(0f, moment.progress());
    }

    @Test
    void rejectsImpossibleLength() {
        assertThrows(IllegalArgumentException.class, () -> new SeasonClock(0, 0));
    }
}
