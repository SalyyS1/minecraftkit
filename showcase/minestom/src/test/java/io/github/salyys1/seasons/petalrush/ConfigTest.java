package io.github.salyys1.seasons.petalrush;

import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.io.StringReader;
import java.util.Properties;

import static org.junit.jupiter.api.Assertions.*;

class ConfigTest {
    private static Config with(String... lines) {
        Properties values = new Properties();
        try {
            values.load(new StringReader(Config.DEFAULTS + "\n" + String.join("\n", lines)));
        } catch (IOException e) {
            throw new AssertionError(e);
        }
        return Config.read(values);
    }

    @Test
    void defaultsAreSafe() {
        Config config = with();
        assertEquals("127.0.0.1", config.address());
        assertEquals(Config.Login.MOJANG, config.login());
        assertFalse(config.openWithoutLogin());
    }

    @Test
    void warnsAboutAnOpenServer() {
        assertTrue(with("login=offline", "address=0.0.0.0").openWithoutLogin());
        assertFalse(with("login=offline").openWithoutLogin());
    }

    @Test
    void mistakesAreNamed() {
        assertTrue(assertThrows(IllegalArgumentException.class, () -> with("port=many")).getMessage().contains("port=many"));
        assertThrows(IllegalArgumentException.class, () -> with("max-players=25"));
        assertThrows(IllegalArgumentException.class, () -> with("login=velocity"));
        assertThrows(IllegalArgumentException.class, () -> with("login=none"));
    }

    @Test
    void bothLanguagesHaveTheSameTexts() {
        assertEquals(Texts.EN.lines().keySet(), Texts.VI.lines().keySet());
        for (Object key : Texts.EN.lines().keySet()) {
            for (String slot : new String[]{"{0}", "{1}", "{2}"}) {
                assertEquals(Texts.EN.lines().getProperty((String) key).contains(slot), Texts.VI.lines().getProperty((String) key).contains(slot), key + " " + slot);
            }
        }
    }
}
