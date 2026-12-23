package io.github.salyys1.bossstage.fight;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.github.salyys1.bossstage.data.LocalText;
import io.github.salyys1.bossstage.data.SkillSpec;
import java.util.List;
import java.util.Random;
import org.junit.jupiter.api.Test;

class SkillPickerTest {
    private static SkillSpec skill(String id, double from, double to, int phase, double cooldown) {
        return new SkillSpec(id, "", new LocalText(id, id), id, 2, cooldown, from, to, phase, null, List.of());
    }

    private final SkillSpec near = skill("near", 0, 5, 1, 4);
    private final SkillSpec far = skill("far", 6, 14, 1, 4);
    private final SkillSpec rage = skill("rage", 0, 5, 2, 4);

    private SkillPicker picker() {
        return new SkillPicker(List.of(near, far, rage), new Random(4));
    }

    @Test
    void obeysRangeAndPhase() {
        assertEquals(near, picker().pick(1, 3, 0).orElseThrow());
        assertEquals(far, picker().pick(1, 10, 0).orElseThrow());
        assertTrue(picker().pick(1, 30, 0).isEmpty());
    }

    @Test
    void waitsForTheCooldownAfterTheClip() {
        SkillPicker picker = picker();
        picker.used(near, 0);
        assertTrue(picker.pick(1, 3, 119).isEmpty());
        assertEquals(near, picker.pick(1, 3, 120).orElseThrow());
    }

    @Test
    void doesNotRepeatWhenThereIsAChoice() {
        SkillPicker picker = picker();
        picker.used(near, -1000);
        for (int i = 0; i < 20; i++) {
            assertNotEquals(near, picker.pick(2, 3, 0).orElseThrow());
        }
    }
}
