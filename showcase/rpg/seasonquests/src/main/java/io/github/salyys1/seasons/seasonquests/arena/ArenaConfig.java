package io.github.salyys1.seasons.seasonquests.arena;

import io.github.salyys1.seasons.common.config.ConfigReader;
import io.github.salyys1.seasons.common.mob.MobSpec;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/** Everything from {@code arena.yml}. */
public record ArenaConfig(
        double radius, int autoStartMinutes, EventRun.Settings schedule, List<List<Group>> waves, MobSpec boss,
        MobSpec minion, Map<String, MobSpec> mobs, int petals, int experience) {

    /** Some mobs of one kind inside a wave. */
    public record Group(MobSpec mob, int count) {
    }

    public static ArenaConfig read(ConfigReader root) {
        Map<String, MobSpec> mobs = MobSpec.readAll(root);
        List<List<Group>> waves = new ArrayList<>();
        for (String line : root.readTexts("waves")) {
            waves.add(readWave(root, mobs, line));
        }
        if (waves.isEmpty()) {
            root.reject("waves", "needs at least one line");
        }
        EventRun.Settings schedule = new EventRun.Settings(
                root.readInt("countdown-seconds", 1, 600), waves.size(), root.readInt("break-seconds", 1, 600),
                root.readInt("empty-seconds", 1, 600), root.readInt("fight-seconds", 10, 3600));
        return new ArenaConfig(root.readDouble("radius", 6, 64), root.readInt("auto-start-minutes", 0, 10_080), schedule,
                List.copyOf(waves), getMob(root, mobs, "boss"), getMob(root, mobs, "minion"), mobs,
                root.readInt("petals", 0, 1_000_000), root.readInt("experience", 0, 1_000_000));
    }

    /** Reads {@code "withered_husk 4, rot_archer 2"}. */
    private static List<Group> readWave(ConfigReader root, Map<String, MobSpec> mobs, String line) {
        List<Group> groups = new ArrayList<>();
        for (String part : line.split(",")) {
            String[] words = part.trim().split("\\s+");
            if (words.length != 2 || !mobs.containsKey(words[0]) || !words[1].matches("[1-9][0-9]?")) {
                root.reject("waves", "must look like 'withered_husk 4, rot_archer 2' with mobs from this file, found '" + line + "'");
            } else {
                groups.add(new Group(mobs.get(words[0]), Integer.parseInt(words[1])));
            }
        }
        return List.copyOf(groups);
    }

    private static MobSpec getMob(ConfigReader root, Map<String, MobSpec> mobs, String key) {
        MobSpec mob = mobs.get(root.readText(key));
        if (mob == null) {
            root.reject(key, "must be a mob from this file");
        }
        return mob;
    }
}
