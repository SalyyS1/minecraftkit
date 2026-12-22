package com.example.template;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.LongSupplier;

/** Remembers when each player may act again. No Bukkit types, so a plain unit test covers it. */
final class Cooldowns {
    private final LongSupplier clockMillis;
    private final Map<UUID, Long> readyAt = new ConcurrentHashMap<>();

    /** @param clockMillis {@code System::currentTimeMillis}, or a fake clock in a test */
    Cooldowns(LongSupplier clockMillis) {
        this.clockMillis = clockMillis;
    }

    /** Starts the cooldown and returns 0, or returns the milliseconds that are left and changes nothing. */
    long tryStart(UUID player, long durationMillis) {
        long now = clockMillis.getAsLong();
        long left = readyAt.getOrDefault(player, 0L) - now;
        if (left > 0) {
            return left;
        }
        readyAt.put(player, now + durationMillis);
        return 0;
    }

    void forget(UUID player) {
        readyAt.remove(player);
    }
}
