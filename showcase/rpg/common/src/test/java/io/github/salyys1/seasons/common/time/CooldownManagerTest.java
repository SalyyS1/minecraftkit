package io.github.salyys1.seasons.common.time;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class CooldownManagerTest {
    private final AtomicLong now = new AtomicLong(1_000);
    private final CooldownManager cooldowns = new CooldownManager(now::get);

    @Test
    void blocksUntilTheTimeHasPassed() {
        assertTrue(cooldowns.tryStart("dash", 500));
        now.addAndGet(499);
        assertFalse(cooldowns.tryStart("dash", 500));
        assertEquals(1, cooldowns.remainingMillis("dash"));
        now.addAndGet(1);
        assertTrue(cooldowns.tryStart("dash", 500));
    }

    @Test
    void aRefusedStartDoesNotExtendTheCooldown() {
        cooldowns.tryStart("dash", 500);
        now.addAndGet(400);
        cooldowns.tryStart("dash", 500);
        assertEquals(100, cooldowns.remainingMillis("dash"));
    }

    @Test
    void namesAreIndependent() {
        cooldowns.tryStart("dash", 500);
        assertTrue(cooldowns.isReady("whip"));
        assertFalse(cooldowns.isReady("dash"));
    }
}
