package io.github.salyys1.bossstage.data;

import java.util.List;

/** One skill: its clip, when it may be used, and its hits in the order they land. */
public record SkillSpec(String id, LocalText name, String clip, double length, double cooldown, double minRange,
        double maxRange, int phase, List<HitSpec> hits) {
    public SkillSpec {
        hits = List.copyOf(hits);
    }
}
