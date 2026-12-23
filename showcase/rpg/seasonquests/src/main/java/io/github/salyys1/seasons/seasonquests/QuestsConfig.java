package io.github.salyys1.seasons.seasonquests;

import io.github.salyys1.seasons.common.config.ConfigReader;
import io.github.salyys1.seasons.seasonquests.arena.ArenaConfig;
import io.github.salyys1.seasons.seasonquests.quest.QuestBook;
import io.github.salyys1.seasons.seasonquests.world.NpcSpec;
import java.time.DateTimeException;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import org.bukkit.configuration.ConfigurationSection;
import org.bukkit.configuration.InvalidConfigurationException;

/** All settings as one immutable snapshot. */
public record QuestsConfig(
        String language, int autosaveTicks, ZoneId zone, double placeRadius, Map<String, NpcSpec> npcs, QuestBook book,
        ArenaConfig arena) {

    public static QuestsConfig read(
            ConfigurationSection config, ConfigurationSection npcs, ConfigurationSection quests, ConfigurationSection arena)
            throws InvalidConfigurationException {
        ConfigReader root = new ConfigReader("config.yml", config);
        ConfigReader npcRoot = new ConfigReader("npcs.yml", npcs);
        ConfigReader questRoot = new ConfigReader("quests.yml", quests);
        ConfigReader arenaRoot = new ConfigReader("arena.yml", arena);
        Map<String, NpcSpec> npcSpecs = NpcSpec.readAll(npcRoot);
        QuestsConfig result = new QuestsConfig(
                root.readText("language"),
                root.readInt("autosave-seconds", 5, 3600) * 20,
                zone(root),
                root.readDouble("place-radius", 1, 64),
                npcSpecs,
                QuestBook.read(questRoot, npcSpecs.keySet()),
                ArenaConfig.read(arenaRoot));
        ConfigReader.throwIfInvalid(List.of(root, npcRoot, questRoot, arenaRoot));
        return result;
    }

    private static ZoneId zone(ConfigReader root) {
        try {
            return ZoneId.of(root.readText("time-zone"));
        } catch (DateTimeException unknown) {
            root.reject("time-zone", "must be a time zone such as UTC or Asia/Ho_Chi_Minh");
            return ZoneOffset.UTC;
        }
    }
}
