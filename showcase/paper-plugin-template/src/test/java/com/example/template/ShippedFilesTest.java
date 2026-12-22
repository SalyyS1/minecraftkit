package com.example.template;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import net.kyori.adventure.text.serializer.plain.PlainTextComponentSerializer;
import org.bukkit.configuration.InvalidConfigurationException;
import org.bukkit.configuration.file.YamlConfiguration;
import org.junit.jupiter.api.Test;

/** Checks the files that go into the jar, after Gradle has filled in the placeholders. */
class ShippedFilesTest {
    private static YamlConfiguration yaml(String name) {
        return assertDoesNotThrow(() -> {
            YamlConfiguration yaml = new YamlConfiguration();
            yaml.load(new InputStreamReader(ShippedFilesTest.class.getResourceAsStream("/" + name), StandardCharsets.UTF_8));
            return yaml;
        });
    }

    @Test
    void theDefaultConfigIsValid() throws Exception {
        Settings settings = Settings.read(yaml("config.yml"));
        assertEquals("Hello, <red>Sam!", PlainTextComponentSerializer.plainText().serialize(settings.greet("<red>Sam")));
    }

    @Test
    void aBrokenConfigIsRefused() {
        YamlConfiguration yaml = yaml("config.yml");
        yaml.set("cooldown-seconds", "soon");
        assertThrows(InvalidConfigurationException.class, () -> Settings.read(yaml));
    }

    @Test
    void theDescriptorNamesARealClass() throws Exception {
        YamlConfiguration descriptor = yaml("paper-plugin.yml");
        assertFalse(descriptor.saveToString().contains("${"));
        Class.forName(descriptor.getString("main"), false, getClass().getClassLoader());
    }
}
