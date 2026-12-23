package io.github.salyys1.seasons.common.time;

import java.util.HashMap;
import java.util.Map;
import java.util.function.LongSupplier;

/** Named cooldowns for one player. The clock is injected so tests do not have to sleep. */
public final class CooldownManager {
    private final LongSupplier clockMillis;
    private final Map<String, Long> readyAt = new HashMap<>();

    public CooldownManager(LongSupplier clockMillis) {
        this.clockMillis = clockMillis;
    }

    public long remainingMillis(String key) {
        return Math.max(0, readyAt.getOrDefault(key, 0L) - clockMillis.getAsLong());
    }

    public boolean isReady(String key) {
        return remainingMillis(key) == 0;
    }

    /** Starts the cooldown and returns true, or returns false and changes nothing if it is still running. */
    public boolean tryStart(String key, long durationMillis) {
        if (!isReady(key)) {
            return false;
        }
        readyAt.put(key, clockMillis.getAsLong() + durationMillis);
        return true;
    }
}
