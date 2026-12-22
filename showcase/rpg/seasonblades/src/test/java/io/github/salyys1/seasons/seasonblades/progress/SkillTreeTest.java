package io.github.salyys1.seasons.seasonblades.progress;

import static org.junit.jupiter.api.Assertions.assertEquals;

import io.github.salyys1.seasons.seasonblades.progress.SkillTree.Bonus;
import io.github.salyys1.seasons.seasonblades.progress.SkillTree.Node;
import io.github.salyys1.seasons.seasonblades.progress.SkillTree.Purchase;
import java.util.Map;
import org.junit.jupiter.api.Test;

class SkillTreeTest {
    private final SkillTree tree = new SkillTree(Map.of(
            "edge", new Node("edge", Bonus.POWER, 0.04, 3, "", 0),
            "aim", new Node("aim", Bonus.CRITICAL_CHANCE, 0.03, 2, "edge", 2)));

    @Test
    void aLevelIsAPoint() {
        assertEquals(0, tree.freePoints(1, Map.of()));
        assertEquals(3, tree.freePoints(6, Map.of("edge", 2)));
    }

    @Test
    void pointsOfDeletedNodesComeBack() {
        assertEquals(5, tree.freePoints(6, Map.of("node_from_an_old_config", 4)));
    }

    @Test
    void explainsWhyANodeCannotBeBought() {
        assertEquals(Purchase.OK, tree.check("edge", 2, Map.of()));
        assertEquals(Purchase.NO_POINTS, tree.check("edge", 1, Map.of()));
        assertEquals(Purchase.MAXED, tree.check("edge", 20, Map.of("edge", 3)));
        assertEquals(Purchase.LOCKED, tree.check("aim", 20, Map.of("edge", 1)));
        assertEquals(Purchase.OK, tree.check("aim", 20, Map.of("edge", 2)));
        assertEquals(Purchase.LOCKED, tree.check("unknown", 20, Map.of()));
    }

    @Test
    void sumsBonusesAndIgnoresRanksAboveTheMaximum() {
        assertEquals(0.12, tree.bonuses(Map.of("edge", 99)).get(Bonus.POWER), 1e-9);
        assertEquals(0.0, tree.bonuses(Map.of()).get(Bonus.CRITICAL_CHANCE), 1e-9);
    }
}
