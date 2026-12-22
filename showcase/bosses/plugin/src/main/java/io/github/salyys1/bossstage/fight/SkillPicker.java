package io.github.salyys1.bossstage.fight;

import io.github.salyys1.bossstage.data.SkillSpec;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.random.RandomGenerator;

/** Decides which skill comes next: it must be ready, fit the phase and reach the target. */
public final class SkillPicker {
    private final List<SkillSpec> skills;
    private final RandomGenerator random;
    private final Map<String, Long> readyAt = new HashMap<>();
    private String last = "";

    public SkillPicker(List<SkillSpec> skills, RandomGenerator random) {
        this.skills = skills;
        this.random = random;
    }

    /** Rare skills and skills of the current phase are more likely; the same skill twice in a row is a last resort. */
    public Optional<SkillSpec> pick(int phase, double distance, long tick) {
        List<SkillSpec> usable = skills.stream()
                .filter(skill -> skill.phase() <= phase)
                .filter(skill -> distance >= skill.minRange() && distance <= skill.maxRange())
                .filter(skill -> readyAt.getOrDefault(skill.id(), 0L) <= tick)
                .toList();
        List<SkillSpec> fresh = usable.stream().filter(skill -> !skill.id().equals(last)).toList();
        List<SkillSpec> pool = fresh.isEmpty() ? usable : fresh;
        double total = pool.stream().mapToDouble(skill -> weight(skill, phase)).sum();
        double roll = random.nextDouble() * total;
        for (SkillSpec skill : pool) {
            roll -= weight(skill, phase);
            if (roll <= 0) {
                return Optional.of(skill);
            }
        }
        return Optional.empty();
    }

    public void used(SkillSpec skill, long tick) {
        last = skill.id();
        readyAt.put(skill.id(), tick + Math.round((skill.cooldown() + skill.length()) * 20));
    }

    /** Longest useful distance of the skills of this phase. */
    public double reach(int phase) {
        return skills.stream().filter(skill -> skill.phase() <= phase).mapToDouble(SkillSpec::maxRange).max().orElse(3);
    }

    private static double weight(SkillSpec skill, int phase) {
        return (1 + skill.cooldown() / 10) * (phase > 1 && skill.phase() == phase ? 2 : 1);
    }
}
