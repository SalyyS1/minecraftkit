package io.github.salyys1.seasons.seasonblades;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.github.salyys1.seasons.common.Season;
import io.github.salyys1.seasons.common.text.MessageManager;
import io.github.salyys1.seasons.seasonblades.skill.SkillCaster;
import io.github.salyys1.seasons.seasonblades.skill.SkillSpec;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;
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

    private static BladesConfig read(YamlConfiguration classes) throws InvalidConfigurationException {
        return BladesConfig.read(yaml("config.yml"), classes, yaml("tree.yml"), yaml("mobs.yml"));
    }

    @Test
    void everySkillHasNumbersAndEveryClassHasThree() throws Exception {
        BladesConfig config = read(yaml("classes.yml"));
        assertEquals(SkillCaster.SKILLS.keySet(), config.classes().values().stream()
                .flatMap(type -> type.skills().stream()).map(SkillSpec::id).collect(Collectors.toSet()));
        config.classes().values().forEach(type -> assertEquals(3, type.combos().size()));
    }

    @Test
    void packModelsAreOffUntilTheOwnerTurnsThemOn() throws Exception {
        YamlConfiguration config = yaml("config.yml");
        assertEquals("minecraft:golden_sword", springModel(config));
        config.set("resource-pack-models", true);
        assertEquals("seasons:spring_blade", springModel(config));
    }

    private static String springModel(YamlConfiguration config) throws InvalidConfigurationException {
        return BladesConfig.read(config, yaml("classes.yml"), yaml("tree.yml"), yaml("mobs.yml"))
                .classes().get(Season.SPRING).model().asString();
    }

    @Test
    void mistakesAreReportedAndNotGuessed() {
        YamlConfiguration classes = yaml("classes.yml");
        classes.set("classes.spring.skills.petal_dash.combo", "LLL");
        classes.set("classes.winter.skills.frost_lance.mana", "much");
        String message = assertThrows(InvalidConfigurationException.class, () -> read(classes)).getMessage();
        assertTrue(message.contains("classes.spring.skills.petal_dash.combo"), message);
        assertTrue(message.contains("classes.winter.skills.frost_lance.mana"), message);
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
    void everythingInTheConfigHasAName() throws Exception {
        Map<String, String> texts = MessageManager.flatten(yaml("lang/en.yml"));
        BladesConfig config = read(yaml("classes.yml"));
        SkillCaster.SKILLS.keySet().forEach(id -> assertTrue(texts.containsKey("skill." + id + ".name"), id));
        config.mobs().keySet().forEach(id -> assertTrue(texts.containsKey("mob." + id), id));
        config.tree().nodes().forEach(node -> assertTrue(texts.containsKey("tree." + node.id()), node.id()));
        for (Season season : Season.values()) {
            assertTrue(texts.containsKey("class." + season.id() + ".name"), season.id());
        }
    }
}
