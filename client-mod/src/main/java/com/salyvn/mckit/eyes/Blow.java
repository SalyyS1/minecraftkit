package com.salyvn.mckit.eyes;

/**
 * A hit reaches the client as two messages: first that it hit, a moment later the new health. Some hits take nothing, and then no health comes.
 * Ticks alone cannot tell the two apart: a slow client runs several ticks in a row without reading a message in between, so time has to pass too.
 */
final class Blow {
    private static final int TICKS = 3;
    private static final long MILLIS = 1000;
    private boolean open;
    private int ticks;
    private long since;

    /** It hit. A second hit does not make the first one wait longer. */
    void hit(long now) {
        if (!open) {
            open = true;
            ticks = 0;
            since = now;
        }
    }

    boolean open() {
        return open;
    }

    /** Asked once in every tick without new health. True once: the hit took nothing. */
    boolean tookNothing(long now) {
        if (!open || ticks++ < TICKS || now - since < MILLIS) {
            return false;
        }
        open = false;
        return true;
    }

    /** The health came, or a new life began. */
    void forget() {
        open = false;
    }
}
