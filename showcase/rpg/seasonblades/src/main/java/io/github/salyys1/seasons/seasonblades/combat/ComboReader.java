package io.github.salyys1.seasons.seasonblades.combat;

import java.util.Collection;
import java.util.function.LongSupplier;

/**
 * Turns clicks into combos such as {@code RLR}. A combo starts with a right click,
 * so plain left-click fighting never triggers one by accident.
 */
public final class ComboReader {
    public static final int LENGTH = 3;

    /** How long after a click on a block or mob its echo may arrive, see {@link #click}. */
    private static final long ECHO_MILLIS = 60;

    private final long windowMillis;
    private final LongSupplier clockMillis;
    private String typed = "";
    private char echoOf;
    private long lastClick = Long.MIN_VALUE / 2;

    /** @param windowMillis longest pause between two clicks of the same combo */
    public ComboReader(long windowMillis, LongSupplier clockMillis) {
        this.windowMillis = windowMillis;
        this.clockMillis = clockMillis;
    }

    /**
     * Adds a click, {@code 'L'} or {@code 'R'}.
     *
     * <p>One press on a block or mob reaches the server twice: first with the thing it touched, then as a click into the
     * air. Only that pair is reduced to one click. Dropping every quick repeat would also drop real clicks of a player
     * with lag, whose clicks arrive in bundles.
     *
     * @param touched true if this click hit a block or a mob
     * @return the finished combo, or an empty string while it is incomplete or matches nothing in {@code known}
     */
    public String click(char button, boolean touched, Collection<String> known) {
        String next = getTyped() + button;
        long now = clockMillis.getAsLong();
        boolean echo = !touched && button == echoOf && now - lastClick < ECHO_MILLIS;
        echoOf = touched ? button : 0;
        if (echo) {
            return "";
        }
        lastClick = now;
        if (known.contains(next)) {
            typed = "";
            return next;
        }
        boolean canContinue = known.stream().anyMatch(combo -> combo.startsWith(next));
        // A wrong last click may still be the first click of a new attempt.
        typed = canContinue ? next : button == 'R' ? "R" : "";
        return "";
    }

    /** What the HUD shows: the clicks so far, or an empty string once the window has passed. */
    public String getTyped() {
        if (clockMillis.getAsLong() - lastClick > windowMillis) {
            typed = "";
        }
        return typed;
    }
}
