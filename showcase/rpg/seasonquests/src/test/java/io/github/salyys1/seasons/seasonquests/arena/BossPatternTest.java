package io.github.salyys1.seasons.seasonquests.arena;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.github.salyys1.seasons.seasonquests.arena.BossPattern.Attack;
import org.junit.jupiter.api.Test;

class BossPatternTest {
    private final BossPattern pattern = new BossPattern();

    @Test
    void repeatsAnOrderThatPlayersCanLearn() {
        for (int round = 0; round < 2; round++) {
            assertEquals(Attack.SLAM, pattern.next(1));
            assertEquals(Attack.SCYTHE, pattern.next(0.9));
            assertEquals(Attack.ROT_RAIN, pattern.next(0.8));
        }
        assertFalse(pattern.enraged());
    }

    @Test
    void getsAngryAtHalfHealthAndStaysAngry() {
        int calm = pattern.pauseTicks();
        pattern.next(1);
        assertEquals(Attack.SUMMON, pattern.next(0.5));
        assertTrue(pattern.pauseTicks() < calm);
        assertEquals(Attack.SCYTHE, pattern.next(0.9), "healing does not calm it down");
    }
}
