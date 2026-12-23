package io.github.salyys1.seasons.common.text;

import io.github.salyys1.seasons.common.config.PluginFiles;
import java.io.IOException;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import net.kyori.adventure.audience.Audience;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.minimessage.MiniMessage;
import net.kyori.adventure.text.minimessage.tag.resolver.Placeholder;
import net.kyori.adventure.text.minimessage.tag.resolver.TagResolver;
import org.bukkit.configuration.InvalidConfigurationException;
import org.bukkit.configuration.file.YamlConfiguration;
import org.bukkit.entity.Player;

/**
 * MiniMessage texts in English and Vietnamese.
 * Each player reads the language of their own client unless the config forces one.
 */
public final class MessageManager {
    private static final String FALLBACK = "en";
    private static final MiniMessage MINI = MiniMessage.miniMessage();

    private final Map<String, Map<String, String>> languages;
    private final String forced;

    /** @param setting {@code auto}, {@code en} or {@code vi} */
    public MessageManager(Map<String, Map<String, String>> languages, String setting) {
        this.languages = Map.copyOf(languages);
        this.forced = languages.containsKey(setting) ? setting : null;
    }

    public static MessageManager load(PluginFiles files, String setting) throws IOException, InvalidConfigurationException {
        Map<String, Map<String, String>> languages = new HashMap<>();
        for (String language : new String[] {FALLBACK, "vi"}) {
            String name = "lang/" + language + ".yml";
            Map<String, String> texts = flatten(files.loadBundled(name));
            texts.putAll(flatten(files.load(name)));
            languages.put(language, Map.copyOf(texts));
        }
        return new MessageManager(languages, setting);
    }

    /** Turns nested YAML into dotted keys, for example {@code quest.first_bloom.name}. */
    public static Map<String, String> flatten(YamlConfiguration yaml) {
        Map<String, String> texts = new HashMap<>();
        for (String key : yaml.getKeys(true)) {
            if (yaml.isString(key)) {
                texts.put(key, yaml.getString(key));
            }
        }
        return texts;
    }

    /** True when the default language has the text. */
    public boolean has(String key) {
        return languages.get(FALLBACK).containsKey(key);
    }

    public Component get(Audience viewer, String key, TagResolver... placeholders) {
        return render(viewer instanceof Player player ? player.locale() : Locale.ENGLISH, key, placeholders);
    }

    /** For text every player sees at once, such as a health bar: the forced language or English. */
    public Component getShared(String key, TagResolver... placeholders) {
        return render(Locale.ENGLISH, key, placeholders);
    }

    public void send(Audience viewer, String key, TagResolver... placeholders) {
        viewer.sendMessage(get(viewer, key, placeholders));
    }

    private Component render(Locale locale, String key, TagResolver... placeholders) {
        String language = forced != null ? forced : locale.getLanguage();
        String text = languages.getOrDefault(language, languages.get(FALLBACK)).get(key);
        // A missing text shows its key: easy to spot, and never an exception in the middle of a fight.
        return text == null ? Component.text(key) : MINI.deserialize(text, placeholders);
    }

    /** Plain value. Player-controlled input stays text and can never become a tag. */
    public static TagResolver asTag(String tag, Object value) {
        return Placeholder.unparsed(tag, String.valueOf(value));
    }

    public static TagResolver asTag(String tag, Component value) {
        return Placeholder.component(tag, value);
    }
}
