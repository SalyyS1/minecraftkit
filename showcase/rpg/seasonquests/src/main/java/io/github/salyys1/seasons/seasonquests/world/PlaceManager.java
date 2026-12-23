package io.github.salyys1.seasons.seasonquests.world;

import io.github.salyys1.seasons.common.config.PluginFiles;
import io.github.salyys1.seasons.common.task.TaskScheduler;
import java.io.IOException;
import java.io.Reader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.logging.Level;
import java.util.logging.Logger;
import org.bukkit.Location;
import org.bukkit.NamespacedKey;
import org.bukkit.Server;
import org.bukkit.World;
import org.bukkit.configuration.ConfigurationSection;
import org.bukkit.configuration.InvalidConfigurationException;
import org.bukkit.configuration.file.YamlConfiguration;

/** Positions that an admin sets in the game: NPCs, quest places and the arena. Kept in {@code places.yml}. */
public final class PlaceManager {
    /** The names this class is used with. */
    public static final String ARENA = "arena.withering";

    public static String npcKey(String id) {
        return "npc." + id;
    }

    public static String questKey(String id) {
        return "place." + id;
    }

    private record Spot(NamespacedKey world, double x, double y, double z, float yaw) {
    }

    private final Path file;
    private final Server server;
    private final TaskScheduler tasks;
    private final Logger logger;
    private final Map<String, Spot> spots = new ConcurrentHashMap<>();

    private PlaceManager(Path file, Server server, TaskScheduler tasks, Logger logger) {
        this.file = file;
        this.server = server;
        this.tasks = tasks;
        this.logger = logger;
    }

    public static PlaceManager load(Path file, Server server, TaskScheduler tasks, Logger logger)
            throws IOException, InvalidConfigurationException {
        PlaceManager places = new PlaceManager(file, server, tasks, logger);
        if (Files.exists(file)) {
            YamlConfiguration yaml = new YamlConfiguration();
            try (Reader reader = Files.newBufferedReader(file)) {
                yaml.load(reader);
            }
            for (String name : yaml.getKeys(true)) {
                ConfigurationSection spot = yaml.getConfigurationSection(name);
                NamespacedKey world = spot == null ? null : NamespacedKey.fromString(spot.getString("world", "?"));
                if (world != null) {
                    places.spots.put(name, new Spot(world, spot.getDouble("x"), spot.getDouble("y"),
                            spot.getDouble("z"), (float) spot.getDouble("yaw")));
                }
            }
        }
        return places;
    }

    /** The position, or null when it is not set or its world is not loaded. */
    public Location get(String name) {
        Spot spot = spots.get(name);
        World world = spot == null ? null : server.getWorld(spot.world());
        return world == null ? null : new Location(world, spot.x(), spot.y(), spot.z(), spot.yaw(), 0);
    }

    public void set(String name, Location at) {
        spots.put(name, new Spot(at.getWorld().getKey(), at.getX(), at.getY(), at.getZ(), at.getYaw()));
        save();
    }

    public boolean remove(String name) {
        boolean existed = spots.remove(name) != null;
        save();
        return existed;
    }

    private void save() {
        YamlConfiguration yaml = new YamlConfiguration();
        spots.forEach((name, spot) -> {
            yaml.set(name + ".world", spot.world().asString());
            yaml.set(name + ".x", spot.x());
            yaml.set(name + ".y", spot.y());
            yaml.set(name + ".z", spot.z());
            yaml.set(name + ".yaw", (double) spot.yaw());
        });
        String content = yaml.saveToString();
        tasks.runAsync(() -> write(content));
    }

    private synchronized void write(String content) {
        try {
            PluginFiles.replace(file, content);
        } catch (IOException failure) {
            logger.log(Level.SEVERE, "Could not save " + file, failure);
        }
    }
}
