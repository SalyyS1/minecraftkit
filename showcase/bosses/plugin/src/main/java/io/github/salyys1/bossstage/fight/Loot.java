package io.github.salyys1.bossstage.fight;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.configuration.ConfigurationSection;
import org.bukkit.entity.ExperienceOrb;
import org.bukkit.inventory.ItemStack;

/** What a beaten boss leaves behind. */
public record Loot(int experience, List<Drop> drops) {
    public record Drop(Material material, int least, int most, double chance) {
    }

    public static Loot read(ConfigurationSection section) {
        if (section == null) {
            return new Loot(0, List.of());
        }
        List<Drop> drops = new ArrayList<>();
        for (Map<?, ?> row : section.getMapList("items")) {
            Material material = Material.matchMaterial(String.valueOf(row.get("item")));
            if (material == null || !material.isItem()) {
                throw new IllegalArgumentException("loot: unknown item " + row.get("item"));
            }
            int least = (int) number(row, "min", 1);
            drops.add(new Drop(material, least, Math.max(least, (int) number(row, "max", least)), number(row, "chance", 1)));
        }
        return new Loot(section.getInt("experience"), List.copyOf(drops));
    }

    private static double number(Map<?, ?> row, String key, double fallback) {
        return row.get(key) instanceof Number value ? value.doubleValue() : fallback;
    }

    void drop(Location place) {
        ThreadLocalRandom random = ThreadLocalRandom.current();
        for (Drop drop : drops) {
            if (random.nextDouble() < drop.chance) {
                place.getWorld().dropItemNaturally(place, ItemStack.of(drop.material, random.nextInt(drop.least, drop.most + 1)));
            }
        }
        if (experience > 0) {
            place.getWorld().spawn(place, ExperienceOrb.class, orb -> orb.setExperience(experience));
        }
    }
}
