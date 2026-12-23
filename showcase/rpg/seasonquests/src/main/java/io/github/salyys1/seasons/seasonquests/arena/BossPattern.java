package io.github.salyys1.seasons.seasonquests.arena;

import java.util.List;

/**
 * Which attack the boss uses next. A fixed order, not a dice roll: players can learn it, and that is the fun.
 * Below half health the order changes and the pauses get shorter.
 */
public final class BossPattern {
    public enum Attack { SLAM, SCYTHE, ROT_RAIN, SUMMON }

    private static final List<Attack> CALM = List.of(Attack.SLAM, Attack.SCYTHE, Attack.ROT_RAIN);
    private static final List<Attack> ENRAGED =
            List.of(Attack.SUMMON, Attack.SCYTHE, Attack.SCYTHE, Attack.ROT_RAIN, Attack.SLAM);

    private boolean enraged;
    private int next;

    /** @param health share of health left, from 0 to 1 */
    public Attack nextAttack(double health) {
        if (!enraged && health <= 0.5) {
            enraged = true;
            next = 0;
        }
        List<Attack> order = enraged ? ENRAGED : CALM;
        return order.get(next++ % order.size());
    }

    public boolean isEnraged() {
        return enraged;
    }

    /** Ticks from the start of one attack to the start of the next. */
    public int pauseTicks() {
        return enraged ? 56 : 84;
    }
}
