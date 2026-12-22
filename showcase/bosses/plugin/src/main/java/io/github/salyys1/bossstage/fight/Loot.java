package io.github.salyys1.bossstage.fight;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.random.RandomGenerator;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.configuration.ConfigurationSection;
import org.bukkit.entity.ExperienceOrb;
import org.bukkit.inventory.ItemStack;

/** What a beaten boss leaves behind. */
public record Loot(int experience, List<Drop> drops) {
    public record Drop(Material material, int least, int most, double chance) {
        /** How many fall this time. 0 is a normal result: bad luck, or a row that starts at 0. */
        int roll(RandomGenerator random) {
            return random.nextDouble() < chance ? random.nextInt(least, most + 1) : 0;
        }
    }

    /** The item of that name, or null when there is none that can lie on the ground. */
    public static Material item(String name) {
        Material material = Material.matchMaterial(name);
        return material == null || material.isAir() || !material.isItem() ? null : material;
    }

    /** Reads what it understands. A wrong row is left out and named in {@code report}, the others still drop. */
    public static Loot read(ConfigurationSection section, Function<String, Material> items, Consumer<String> report) {
        if (section == null) {
            return new Loot(0, List.of());
        }
        List<Drop> drops = new ArrayList<>();
        List<?> rows = section.getList("items", List.of());
        for (int i = 0; i < rows.size(); i++) {
            String where = "config.yml, loot, row " + (i + 1) + ": ";
            if (!(rows.get(i) instanceof Map<?, ?> row) || row.get("item") == null) {
                report.accept(where + "needs the form { item: diamond, min: 1, max: 3, chance: 0.5 }. The row was left out.");
                continue;
            }
            Material material = items.apply(String.valueOf(row.get("item")));
            if (material == null) {
                report.accept(where + "there is no item " + row.get("item") + ". The row was left out.");
                continue;
            }
            int least = Math.max(0, (int) number(row, "min", 1));
            drops.add(new Drop(material, least, Math.max(least, (int) number(row, "max", least)), number(row, "chance", 1)));
        }
        return new Loot(section.getInt("experience"), List.copyOf(drops));
    }

    private static double number(Map<?, ?> row, String key, double fallback) {
        return row.get(key) instanceof Number value ? value.doubleValue() : fallback;
    }

    void drop(Location place) {
        for (Drop drop : drops) {
            int left = drop.roll(ThreadLocalRandom.current());
            while (left > 0) {                          // a stack of 0 is an error, one above the limit is not saved
                int stack = Math.min(left, drop.material.getMaxStackSize());
                place.getWorld().dropItemNaturally(place, ItemStack.of(drop.material, stack));
                left -= stack;
            }
        }
        if (experience > 0) {
            place.getWorld().spawn(place, ExperienceOrb.class, orb -> orb.setExperience(experience));
        }
    }
}
