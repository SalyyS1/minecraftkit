package io.github.salyys1.seasons.seasonblades.combat;

/**
 * The one place where damage is calculated. Melee, skills and tests all call {@link #damage}.
 *
 * <pre>damage = base x power x (1 + perLevel x (level - 1)) x (1 + powerBonus) x critical x 100 / (100 + defense)</pre>
 */
public record DamageFormula(double base, double perLevel, double criticalMultiplier) {

    /**
     * @param power multiplier of the attack: 1 for a full melee swing, more for a skill
     * @param powerBonus from the skill tree, 0.2 means +20%
     * @param defense of the target; 100 halves the damage, and no value can reduce it to zero
     */
    public double damage(double power, int level, double powerBonus, boolean critical, double defense) {
        double attack = base * power * (1 + perLevel * (level - 1)) * (1 + powerBonus);
        double mitigation = 100 / (100 + Math.max(0, defense));
        return attack * (critical ? criticalMultiplier : 1) * mitigation;
    }

    /** Healing ignores critical hits and defence, so a support player can predict it. */
    public double healing(double power, int level, double powerBonus) {
        return damage(power, level, powerBonus, false, 0);
    }
}
