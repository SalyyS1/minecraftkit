package io.github.salyys1.seasons.petalrush;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.TextComponent;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Properties;

/** Every text a player sees, in the language of that player's game. */
enum Texts {
    EN, VI;

    private final Properties lines = new Properties();

    Texts() {
        String file = "/texts/" + name().toLowerCase(Locale.ROOT) + ".properties";
        try (InputStream in = Texts.class.getResourceAsStream(file)) {
            if (in == null) throw new IOException(file + " is missing");
            lines.load(new InputStreamReader(in, StandardCharsets.UTF_8));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    static Texts of(Locale locale) {
        return locale != null && locale.getLanguage().equals("vi") ? VI : EN;
    }

    String id() {
        return name().toLowerCase(Locale.ROOT);
    }

    Properties lines() {
        return lines;
    }

    /** {0}, {1} ... are replaced. Values are put in as plain text, never parsed. */
    String plain(String key, Object... values) {
        String line = lines.getProperty(key);
        if (line == null) throw new IllegalArgumentException("no text " + key);
        for (int i = 0; i < values.length; i++) line = line.replace("{" + i + "}", String.valueOf(values[i]));
        return line;
    }

    TextComponent text(String key, Object... values) {
        return Component.text(plain(key, values));
    }
}
