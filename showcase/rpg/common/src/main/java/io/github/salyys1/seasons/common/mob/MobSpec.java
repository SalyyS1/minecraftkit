package io.github.salyys1.seasons.common.mob;

import io.github.salyys1.seasons.common.config.ConfigReader;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import org.bukkit.Color;
import org.bukkit.Material;
import org.bukkit.entity.EntityType;

/**
 * A custom mob as written in {@code mobs.yml}. The visible name is the message {@code mob.<id>}.
 *
 * @param slamRadius size of the telegraphed ground slam, 0 for mobs that only bite
 * @param robe dye colour of the leather armour, or null for none
 */
public record MobSpec(
        String id, EntityType type, double health, double damage, double speed, double scale, double defense,
        int experience, double slamRadius, Color robe, Map<Slot, Material> equipment) {

    public enum Slot { HEAD, HAND }

    public static Map<String, MobSpec> readAll(ConfigReader root) {
        Map<String, MobSpec> specs = new LinkedHashMap<>();
        for (ConfigReader mob : root.getSections("mobs")) {
            specs.put(mob.getId(), read(mob));
        }
        return Map.copyOf(specs);
    }

    private static MobSpec read(ConfigReader mob) {
        EntityType type = mob.readEnum("type", EntityType.class);
        if (!type.isAlive() || !type.isSpawnable()) {
            mob.reject("type", "must be a living entity");
        }
        Map<Slot, Material> equipment = new HashMap<>();
        if (mob.has("head")) {
            equipment.put(Slot.HEAD, mob.readEnum("head", Material.class));
        }
        if (mob.has("hand")) {
            equipment.put(Slot.HAND, mob.readEnum("hand", Material.class));
        }
        return new MobSpec(
                mob.getId(),
                type,
                mob.readDouble("health", 1, 1024),
                mob.readDouble("damage", 0, 1000),
                mob.readDouble("speed", 0, 1),
                mob.readDouble("scale", 0.1, 8),
                mob.readDouble("defense", 0, 10_000),
                mob.readInt("experience", 0, 100_000),
                mob.has("slam-radius") ? mob.readDouble("slam-radius", 0, 12) : 0,
                mob.has("robe") ? readColor(mob) : null,
                Map.copyOf(equipment));
    }

    private static Color readColor(ConfigReader mob) {
        String text = mob.readText("robe");
        if (!text.matches("#[0-9a-fA-F]{6}")) {
            mob.reject("robe", "must look like '#D9662B'");
            return Color.WHITE;
        }
        return Color.fromRGB(Integer.parseInt(text.substring(1), 16));
    }
}
