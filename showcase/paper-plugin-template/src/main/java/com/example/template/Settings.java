package com.example.template;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.minimessage.MiniMessage;
import net.kyori.adventure.text.minimessage.tag.resolver.Placeholder;
import org.bukkit.configuration.ConfigurationSection;
import org.bukkit.configuration.InvalidConfigurationException;

/** The whole config as one immutable value. It either reads completely or throws, so there is no half-valid state. */
record Settings(String greeting, int cooldownSeconds) {
    static Settings read(ConfigurationSection config) throws InvalidConfigurationException {
        String greeting = config.getString("greeting", "");
        if (greeting.isBlank()) {
            throw new InvalidConfigurationException("config.yml: greeting must not be empty");
        }
        if (!config.isInt("cooldown-seconds") || config.getInt("cooldown-seconds") < 0) {
            throw new InvalidConfigurationException("config.yml: cooldown-seconds must be a whole number, 0 or more");
        }
        return new Settings(greeting, config.getInt("cooldown-seconds"));
    }

    /** The name is inserted as plain text: a player called {@code <red>} cannot change the message. */
    Component greet(String player) {
        return MiniMessage.miniMessage().deserialize(greeting, Placeholder.unparsed("player", player));
    }
}
