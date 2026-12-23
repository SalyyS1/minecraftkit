package io.github.salyys1.bossstage.data;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.github.salyys1.bossstage.shape.Shape;
import java.io.StringReader;
import java.util.List;
import org.junit.jupiter.api.Test;

class BossReaderTest {
    private static final String BOSS = """
            {"id": "boss_test", "name": {"en": "Test", "vi": "Thử"}, "title": {"en": "The first", "vi": ""}, "scale": 1.5,
             "hitbox": [2, 3.5], "health": 600, "speed": 0.25, "bar": "#FF8000", "phase2_at": 0.5,
             "skills": [{"id": "skill_slam", "name": {"en": "Slam", "vi": "Dậm"}, "clip": "skill_slam", "length": 2.4, "cooldown": 7,
               "range": [0, 8], "phase": 2, "hits": [
                 {"at": 1.6, "shape": "ring", "radius": 6, "width": 2, "damage": 8, "effect": "burn"},
                 {"at": 1.1, "shape": "SHAPE", "radius": 4, "damage": 8, "push": -0.8, "lift": 0.3, "particle": "minecraft:flame"}]}]}
            """;

    private static BossSpec read(String json) {
        return BossReader.read(new StringReader(json));
    }

    @Test
    void readsEveryField() {
        BossSpec boss = read(BOSS.replace("SHAPE", "circle"));
        assertEquals("Thử", boss.name().in("vi"));
        assertEquals("The first", boss.title().in("vi"), "an empty translation falls back to English");
        assertEquals(3.5, boss.height());
        assertEquals(0xFF8000, boss.barColor());
        assertEquals(new SecondForm(0.5, "phase2", "rage", List.of(), List.of()), boss.second(), "the usual words, when the file does not say more");
        SkillSpec skill = boss.skill("slam").orElseThrow();
        assertEquals(skill, boss.skill("skill_slam").orElseThrow());
        assertEquals(2, skill.phase());
        assertEquals(8, skill.maxRange());
        assertEquals(1.1, skill.hits().getFirst().at(), "hits are sorted by time");
        assertEquals(-0.8, skill.hits().getFirst().push());
        assertEquals(Shape.RING, skill.hits().getLast().shape());
        assertEquals(Effect.BURN, skill.hits().getLast().effect());
    }

    @Test
    void findsNewSkillsByTheirOldId() {
        BossSpec boss = read(BOSS.replace("SHAPE", "circle").replace("skill_slam", "slam").replace("\"phase2_at\"", "\"phase2_clips\": \"burning\", \"phase2_at\""));
        assertEquals("slam", boss.skill("skill_slam").orElseThrow().id());
        assertEquals("burning", boss.second().word());
    }

    @Test
    void findsRenamedSkillsByTheNameTheyHad() {
        BossSpec boss = read(BOSS.replace("SHAPE", "circle").replace("\"id\": \"skill_slam\"", "\"id\": \"temple_slam\", \"was\": \"slam\""));
        assertEquals("temple_slam", boss.skill("skill_slam").orElseThrow().id());
        assertEquals("temple_slam", boss.skill("slam").orElseThrow().id());
        assertTrue(boss.skill("jump").isEmpty());
    }

    @Test
    void readsTheSecondFormAndWhatGathersBeforeABlow() {
        BossSpec boss = read(BOSS.replace("SHAPE", "circle").replace("\"skills\"", "\"phase2_clip\": \"enrage\", \"phase2_show\": [\"warpaint\"], \"phase2_hide\": [\"mane\", \"armor\"], \"skills\"")
                .replace("\"cooldown\"", "\"charge\": {\"from\": \"mouth\", \"particle\": \"minecraft:flame\"}, \"cooldown\""));
        assertEquals(new SecondForm(0.5, "enrage", "rage", List.of("warpaint"), List.of("mane", "armor")), boss.second());
        assertEquals(new Charge("mouth", "minecraft:flame"), boss.skills().getFirst().charge());
    }

    @Test
    void walkSpeedHasAUsefulDefault() {
        assertEquals(2.75, read(BOSS.replace("SHAPE", "circle")).walkSpeed(), 0.01);
    }

    @Test
    void namesTheMistake() {
        String unknown = assertThrows(IllegalArgumentException.class, () -> read(BOSS.replace("SHAPE", "blob"))).getMessage();
        assertTrue(unknown.contains("skill_slam") && unknown.contains("blob"), unknown);
        String late = assertThrows(IllegalArgumentException.class,
                () -> read(BOSS.replace("SHAPE", "circle").replace("\"length\": 2.4", "\"length\": 1"))).getMessage();
        assertTrue(late.contains("later than the end"), late);
        assertThrows(IllegalArgumentException.class, () -> read("{\"name\": \"x\"}"));
        assertThrows(IllegalArgumentException.class, () -> read("[1, 2"));
    }
}
