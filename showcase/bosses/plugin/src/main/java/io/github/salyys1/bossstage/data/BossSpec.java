package io.github.salyys1.bossstage.data;

import java.util.List;
import java.util.Optional;

/**
 * Everything the plugin knows about a boss.
 *
 * @param speed movement speed attribute, as for vanilla mobs
 * @param walkSpeed blocks per second for which the walk clip was made; the clip plays faster or slower to match
 * @param barColor RGB
 * @param phaseTwoAt share of health at which the second phase starts; 0 means there is none
 */
public record BossSpec(String id, LocalText name, LocalText title, double scale, double width, double height,
        double health, double speed, double walkSpeed, int barColor, double phaseTwoAt, List<SkillSpec> skills) {
    public BossSpec {
        skills = List.copyOf(skills);
    }

    public Optional<SkillSpec> skill(String skillId) {
        return skills.stream().filter(skill -> skill.id().equals(skillId) || skill.id().equals("skill_" + skillId)).findFirst();
    }
}
