package io.github.salyys1.bossstage.data;

import java.util.List;

/**
 * One skill: its clip, when it may be used, and its hits in the order they land.
 *
 * @param was id of the skill in earlier versions, or an empty text
 * @param charge what gathers on the boss before the first hit, or null
 */
public record SkillSpec(String id, String was, LocalText name, String clip, double length, double cooldown, double minRange,
        double maxRange, int phase, Charge charge, List<HitSpec> hits) {
    public SkillSpec {
        hits = List.copyOf(hits);
    }
}
