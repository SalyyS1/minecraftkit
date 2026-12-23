package io.github.salyys1.seasons.seasonblades.skill;

/** The behaviour of one skill. Mana, cooldown and level were already checked when this runs. */
@FunctionalInterface
public interface Skill {
    void cast(SkillCast cast);
}
