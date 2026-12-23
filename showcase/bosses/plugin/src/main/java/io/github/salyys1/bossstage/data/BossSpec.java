package io.github.salyys1.bossstage.data;

import java.util.List;
import java.util.Optional;

/**
 * Everything the plugin knows about a boss.
 *
 * @param speed movement speed attribute, as for vanilla mobs
 * @param walkSpeed blocks per second for which the walk clip was made; the clip plays faster or slower to match
 * @param barColor RGB
 * @param second the second phase
 */
public record BossSpec(String id, LocalText name, LocalText title, double scale, double width, double height,
        double health, double speed, double walkSpeed, int barColor, SecondForm second, List<SkillSpec> skills) {
    public BossSpec {
        skills = List.copyOf(skills);
    }

    /** Finds a skill by its id, or by the id it had in an earlier version. Version 1.0 wrote every id with "skill_" in front. */
    public Optional<SkillSpec> skill(String skillId) {
        String wanted = withoutPrefix(skillId);
        return skills.stream().filter(skill -> withoutPrefix(skill.id()).equals(wanted)).findFirst()
                .or(() -> skills.stream().filter(skill -> withoutPrefix(skill.was()).equals(wanted)).findFirst());
    }

    private static String withoutPrefix(String id) {
        return id.startsWith("skill_") ? id.substring("skill_".length()) : id;
    }
}
