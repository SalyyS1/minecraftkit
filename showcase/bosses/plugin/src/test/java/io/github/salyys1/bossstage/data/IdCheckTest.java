package io.github.salyys1.bossstage.data;

import static org.junit.jupiter.api.Assertions.assertEquals;

import io.github.salyys1.bossstage.shape.Shape;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class IdCheckTest {
    private static HitSpec hit(String particle, String sound) {
        return new HitSpec(1, Shape.CIRCLE, 3, 1, 1, 1, 5, 0, 0, Effect.NONE, particle, sound);
    }

    @Test
    void replacesAndNamesWrongIds() {
        LocalText name = new LocalText("x", "x");
        SkillSpec skill = new SkillSpec("skill_a", "", name, "skill_a", 2, 5, 0, 5, 1, new Charge("mouth", "minecraft:none"), List.of(hit("minecraft:flame", "minecraft:nope"), hit("", "")));
        BossSpec boss = new BossSpec("boss_x", name, name, 1, 1, 2, 10, 0.2, 1, 0, new SecondForm(0, "phase2", "rage", List.of(), List.of()), List.of(skill));
        List<String> wrong = new ArrayList<>();
        BossSpec clean = new IdCheck("minecraft:flame"::equals, id -> false).clean(boss, wrong::add);
        List<HitSpec> hits = clean.skills().getFirst().hits();
        assertEquals("minecraft:flame", hits.getFirst().particle());
        assertEquals(IdCheck.SPARE_SOUND, hits.getFirst().sound());
        assertEquals("", hits.getLast().particle());
        assertEquals(new Charge("mouth", IdCheck.SPARE_PARTICLE), clean.skills().getFirst().charge());
        assertEquals(List.of("boss_x, skill_a: unknown particle minecraft:none, using " + IdCheck.SPARE_PARTICLE,
                "boss_x, skill_a: unknown sound minecraft:nope, using " + IdCheck.SPARE_SOUND), wrong);
    }
}
