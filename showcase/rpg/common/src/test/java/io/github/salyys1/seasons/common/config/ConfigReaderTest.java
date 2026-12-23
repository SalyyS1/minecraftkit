package io.github.salyys1.seasons.common.config;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.bukkit.configuration.InvalidConfigurationException;
import org.bukkit.configuration.file.YamlConfiguration;
import org.junit.jupiter.api.Test;

class ConfigReaderTest {
    private enum Size { SMALL, LARGE }

    private static ConfigReader reader(String yaml) throws InvalidConfigurationException {
        YamlConfiguration config = new YamlConfiguration();
        config.loadFromString(yaml);
        return new ConfigReader("test.yml", config);
    }

    @Test
    void reportsEveryProblemWithItsPath() throws Exception {
        ConfigReader reader = reader("mana: {base: lots, regen: 99}\nsize: medium\n");
        ConfigReader mana = reader.getSection("mana");
        mana.readDouble("base", 0, 10);
        mana.readDouble("regen", 0, 10);
        reader.readEnum("size", Size.class);
        var failure = assertThrows(InvalidConfigurationException.class, () -> ConfigReader.throwIfInvalid(List.of(reader)));
        assertEquals("""
                test.yml: mana.base needs a number
                test.yml: mana.regen must be between 0.0 and 10.0, found 99.0
                test.yml: size must be one of [SMALL, LARGE], found 'medium'""", failure.getMessage());
    }

    @Test
    void readsValidValues() throws Exception {
        ConfigReader reader = reader("count: 3\nsize: large\nitems: {a: {n: 1}, b: {n: 2}}\n");
        assertEquals(3, reader.readInt("count", 0, 5));
        assertEquals(Size.LARGE, reader.readEnum("size", Size.class));
        assertEquals(List.of("a", "b"), reader.getSections("items").stream().map(ConfigReader::getId).toList());
        assertDoesNotThrow(() -> ConfigReader.throwIfInvalid(List.of(reader)));
    }
}
