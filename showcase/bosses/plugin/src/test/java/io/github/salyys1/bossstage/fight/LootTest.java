package io.github.salyys1.bossstage.fight;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.TreeSet;
import org.bukkit.Material;
import org.bukkit.configuration.file.YamlConfiguration;
import org.junit.jupiter.api.Test;

class LootTest {
    private static final Map<String, Material> ITEMS = Map.of("diamond", Material.DIAMOND, "golden_apple", Material.GOLDEN_APPLE);

    private final List<String> report = new ArrayList<>();

    private Loot read(String... rows) {
        YamlConfiguration config = new YamlConfiguration();
        try {
            config.loadFromString("loot:\n  experience: 500\n  items:\n    - " + String.join("\n    - ", rows) + "\n");
        } catch (org.bukkit.configuration.InvalidConfigurationException broken) {
            throw new AssertionError(broken);
        }
        return Loot.read(config.getConfigurationSection("loot"), ITEMS::get, report::add);
    }

    @Test
    void aWrongRowCostsOnlyItself() {
        Loot loot = read("{ item: dimond, min: 1 }", "golden_apple", "{ item: diamond, min: 2, max: 4 }");
        assertEquals(List.of(new Loot.Drop(Material.DIAMOND, 2, 4, 1)), loot.drops());
        assertEquals(500, loot.experience());
        assertEquals(2, report.size());
        assertTrue(report.getFirst().contains("row 1") && report.getFirst().contains("dimond"), report.getFirst());
        assertTrue(report.get(1).contains("row 2"), report.get(1));
    }

    @Test
    void aRowMayStartAtNothing() {
        Loot.Drop drop = read("{ item: diamond, min: 0, max: 3 }").drops().getFirst();
        Set<Integer> seen = new TreeSet<>();
        Random random = new Random(4);
        for (int i = 0; i < 200; i++) {
            seen.add(drop.roll(random));
        }
        assertEquals(Set.of(0, 1, 2, 3), seen);
        assertEquals(0, new Loot.Drop(Material.DIAMOND, 1, 1, 0).roll(random));
        assertEquals(0, read("{ item: diamond, min: -5, max: -2 }").drops().getFirst().roll(random));
    }
}
