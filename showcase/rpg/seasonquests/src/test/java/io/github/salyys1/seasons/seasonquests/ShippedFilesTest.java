package io.github.salyys1.seasons.seasonquests;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.github.salyys1.seasons.common.text.MessageManager;
import io.github.salyys1.seasons.seasonquests.quest.Quest;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import net.kyori.adventure.text.minimessage.MiniMessage;
import org.bukkit.configuration.InvalidConfigurationException;
import org.bukkit.configuration.file.YamlConfiguration;
import org.junit.jupiter.api.Test;

/** The files inside the jar must work without any edit. */
class ShippedFilesTest {
    private static YamlConfiguration yaml(String name) {
        return assertDoesNotThrow(() -> {
            YamlConfiguration config = new YamlConfiguration();
            config.load(new InputStreamReader(Objects.requireNonNull(
                    ShippedFilesTest.class.getResourceAsStream("/" + name), name), StandardCharsets.UTF_8));
            return config;
        });
    }

    private static QuestsConfig read(YamlConfiguration quests) throws InvalidConfigurationException {
        return QuestsConfig.read(yaml("config.yml"), yaml("npcs.yml"), quests, yaml("arena.yml"));
    }

    @Test
    void theDefaultsAreValid() throws Exception {
        QuestsConfig config = read(yaml("quests.yml"));
        assertEquals(4, config.npcs().size());
        assertEquals(3, config.arena().waves().size());
        assertEquals(3, config.book().dailyOffer(20_000).size());
    }

    @Test
    void mistakesAreReportedAndNotGuessed() {
        YamlConfiguration quests = yaml("quests.yml");
        quests.set("quests.first_bloom.giver", "nobody");
        quests.set("quests.star_map.requires", "the_withering");
        quests.set("quests.still_waters.objectives", List.of("collect no_such_item 3"));
        String message = assertThrows(InvalidConfigurationException.class, () -> read(quests)).getMessage();
        assertTrue(message.contains("quests.first_bloom.giver"), message);
        assertTrue(message.contains("quests.star_map.requires"), message);
        assertTrue(message.contains("quests.still_waters.objectives"), message);
    }

    @Test
    void bothLanguagesHaveTheSameTexts() {
        Map<String, String> english = MessageManager.flatten(yaml("lang/en.yml"));
        Map<String, String> vietnamese = MessageManager.flatten(yaml("lang/vi.yml"));
        assertEquals(english.keySet(), vietnamese.keySet());
        for (Map<String, String> texts : List.of(english, vietnamese)) {
            texts.values().forEach(text -> assertDoesNotThrow(() -> MiniMessage.miniMessage().deserialize(text)));
        }
    }

    @Test
    void everythingInTheConfigHasAText() throws Exception {
        Map<String, String> texts = MessageManager.flatten(yaml("lang/en.yml"));
        QuestsConfig config = read(yaml("quests.yml"));
        for (Quest quest : config.book().getAll()) {
            for (String part : List.of("name", "text", "done")) {
                assertTrue(texts.containsKey("quest." + quest.id() + "." + part), quest.id() + "." + part);
            }
        }
        config.npcs().keySet().forEach(id -> assertTrue(texts.containsKey("npc." + id + ".idle"), id));
        config.arena().mobs().keySet().forEach(id -> assertTrue(texts.containsKey("mob." + id), id));
    }
}
