package io.github.salyys1.seasons.seasonblades.skill;

import io.github.salyys1.seasons.common.config.ConfigReader;

/**
 * The numbers of one skill from {@code classes.yml}. The behaviour lives in the class of its season.
 *
 * @param power damage multiplier for {@code DamageFormula}; skills that hit repeatedly use it for each hit
 * @param range blocks the skill reaches from the caster
 * @param radius blocks around its centre line or centre point
 * @param durationTicks how long a lasting effect stays
 */
public record SkillSpec(
        String id, String combo, int unlockLevel, double mana, long cooldownMillis,
        double power, double range, double radius, int durationTicks) {

    public static SkillSpec read(ConfigReader skill) {
        String combo = skill.readText("combo");
        if (!combo.matches("R[LR]{2}")) {
            skill.reject("combo", "must be R followed by two of L or R, found '" + combo + "'");
        }
        return new SkillSpec(
                skill.getId(),
                combo,
                skill.readInt("unlock-level", 1, 1000),
                skill.readDouble("mana", 0, 10_000),
                Math.round(skill.readDouble("cooldown", 0, 3600) * 1000),
                skill.readDouble("power", 0, 1000),
                skill.readDouble("range", 0, 48),
                skill.readDouble("radius", 0, 16),
                (int) Math.round(skill.readDouble("duration", 0, 60) * 20));
    }
}
