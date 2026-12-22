package com.example.template;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class CooldownsTest {
    private final UUID player = new UUID(1, 1);
    private final AtomicLong now = new AtomicLong(1_000);
    private final Cooldowns cooldowns = new Cooldowns(now::get);

    @Test
    void waitsForTheWholeTime() {
        assertEquals(0, cooldowns.tryStart(player, 500));
        now.addAndGet(400);
        assertEquals(100, cooldowns.tryStart(player, 500));
        now.addAndGet(100);
        assertEquals(0, cooldowns.tryStart(player, 500));
    }

    @Test
    void playersDoNotShareACooldown() {
        cooldowns.tryStart(player, 500);
        assertEquals(0, cooldowns.tryStart(new UUID(2, 2), 500));
    }
}
