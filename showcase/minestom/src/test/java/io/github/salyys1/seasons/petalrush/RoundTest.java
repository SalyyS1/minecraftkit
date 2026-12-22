package io.github.salyys1.seasons.petalrush;

import io.github.salyys1.seasons.petalrush.Round.Change;
import io.github.salyys1.seasons.petalrush.Round.Medal;
import io.github.salyys1.seasons.petalrush.Round.Phase;
import org.junit.jupiter.api.Test;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

class RoundTest {
    private final Round round = new Round(new Round.Times(20, 5, 60, 8));
    private final UUID ann = new UUID(0, 1), bo = new UUID(0, 2), cy = new UUID(0, 3);

    private void until(Phase phase) {
        for (int i = 0; i < 5000 && round.phase() != phase; i++) round.tick();
        assertEquals(phase, round.phase());
    }

    private void play(UUID... players) {
        for (UUID player : players) round.join(player);
        for (UUID player : players) round.ready(player);
        until(Phase.PLAYING);
    }

    @Test
    void lobbyWaitsUntilSomebodyIsReady() {
        round.join(ann);
        for (int i = 0; i < 2000; i++) assertEquals(Change.NONE, round.tick());
        assertTrue(round.waiting());
        assertEquals(20, round.secondsLeft());
    }

    @Test
    void startsAtOnceWhenAllAreReady() {
        round.join(ann);
        assertTrue(round.ready(ann));
        assertFalse(round.ready(ann), "saying it twice changes nothing");
        assertEquals(Change.PHASE, round.tick());
        assertEquals(Phase.COUNTDOWN, round.phase());
    }

    @Test
    void oneReadyPlayerStartsTheClockForTheOthers() {
        round.join(ann);
        round.join(bo);
        round.ready(ann);
        for (int i = 0; i < 20 * Round.TICKS - 1; i++) assertNotEquals(Change.PHASE, round.tick());
        assertEquals(Change.PHASE, round.tick());
        until(Phase.PLAYING);
        assertTrue(round.racing(bo), "everybody who is there plays");
    }

    @Test
    void roundLastsExactlyItsTime() {
        play(ann);
        int ticks = 0;
        while (round.phase() == Phase.PLAYING) {
            round.tick();
            ticks++;
        }
        assertEquals(60 * Round.TICKS, ticks);
        assertEquals(Phase.RESULT, round.phase());
    }

    @Test
    void latecomerWatchesThisRoundAndPlaysTheNext() {
        play(ann);
        round.join(bo);
        assertEquals(-1, round.collect(bo, 1));
        until(Phase.LOBBY);
        round.ready(ann);
        round.ready(bo);
        until(Phase.PLAYING);
        assertEquals(1, round.collect(bo, 1));
        assertEquals(0, round.score(ann), "scores start again at zero");
    }

    @Test
    void shakingTakesThreeAndThenProtects() {
        play(ann, bo);
        round.collect(bo, 5);
        assertEquals(3, round.shake(bo));
        assertEquals(0, round.shake(bo));
        for (int i = 0; i < Round.SHAKE_PROTECTION; i++) round.tick();
        assertEquals(2, round.shake(bo), "never below zero");
        assertEquals(0, round.score(bo));
    }

    @Test
    void equalScoresShareAPlace() {
        play(ann, bo, cy);
        round.collect(ann, 4);
        round.collect(bo, 7);
        round.collect(cy, 7);
        assertEquals("[1, 1, 3]", round.standings().stream().map(Round.Standing::place).toList().toString());
        assertEquals(ann, round.standings().getLast().player());
    }

    @Test
    void emptyServerGoesBackToTheLobby() {
        play(ann);
        round.leave(ann);
        assertEquals(Change.PHASE, round.tick());
        assertEquals(Phase.LOBBY, round.phase());
        assertTrue(round.waiting());
    }

    @Test
    void roundEndsWhenOnlyWatchersAreLeft() {
        play(ann);
        round.join(bo);
        round.leave(ann);
        round.tick();
        assertEquals(Phase.LOBBY, round.phase());
    }

    @Test
    void nothingCountsOutsideTheRound() {
        round.join(ann);
        assertEquals(-1, round.collect(ann, 1));
        assertEquals(0, round.shake(ann));
        assertEquals(0, round.fall(ann));
    }

    @Test
    void medalsFollowTheLengthOfTheRound() {
        assertEquals(Medal.NONE, round.medal(5));
        assertEquals(Medal.BRONZE, round.medal(12));
        assertEquals(Medal.GOLD, round.medal(32));
        assertEquals(Medal.SILVER, new Round(new Round.Times(1, 1, 90, 1)).medal(33));
    }
}
