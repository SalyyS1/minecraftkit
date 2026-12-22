package io.github.salyys1.seasons.common.config;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.bukkit.configuration.ConfigurationSection;
import org.bukkit.configuration.InvalidConfigurationException;

/**
 * Reads typed values from YAML and remembers every problem instead of stopping at the first one.
 * Call {@link #throwIfInvalid} once at the end: an admin then sees all mistakes in one message.
 */
public final class ConfigReader {
    private final ConfigurationSection section;
    private final String path;
    private final List<String> problems;

    public ConfigReader(String fileName, ConfigurationSection root) {
        this(root, fileName + ": ", new ArrayList<>());
    }

    private ConfigReader(ConfigurationSection section, String path, List<String> problems) {
        this.section = section;
        this.path = path;
        this.problems = problems;
    }

    /** The key of this section, which the config files use as the id. */
    public String id() {
        return section.getName();
    }

    public boolean has(String key) {
        return section.isSet(key);
    }

    public double number(String key, double min, double max) {
        if (!section.isDouble(key) && !section.isInt(key)) {
            return problem(key, "needs a number", min);
        }
        double value = section.getDouble(key);
        if (!(value >= min && value <= max)) {
            return problem(key, "must be between " + min + " and " + max + ", found " + value, min);
        }
        return value;
    }

    public int integer(String key, int min, int max) {
        if (!section.isInt(key)) {
            return problem(key, "needs a whole number", min);
        }
        return (int) number(key, min, max);
    }

    public String text(String key) {
        String value = section.getString(key);
        return value == null || value.isBlank() ? problem(key, "is missing", "") : value;
    }

    public String text(String key, String fallback) {
        return has(key) ? text(key) : fallback;
    }

    public List<String> texts(String key) {
        return List.copyOf(section.getStringList(key));
    }

    public boolean flag(String key, boolean fallback) {
        if (has(key) && !section.isBoolean(key)) {
            return problem(key, "must be true or false", fallback);
        }
        return section.getBoolean(key, fallback);
    }

    public <E extends Enum<E>> E choice(String key, Class<E> type) {
        String value = text(key);
        E[] options = type.getEnumConstants();
        for (E option : options) {
            if (option.name().equalsIgnoreCase(value)) {
                return option;
            }
        }
        String hint = options.length <= 12 ? "one of " + Arrays.toString(options) : "a valid " + type.getSimpleName();
        return problem(key, "must be " + hint + ", found '" + value + "'", options[0]);
    }

    public ConfigReader child(String key) {
        ConfigurationSection child = section.getConfigurationSection(key);
        if (child == null) {
            problem(key, "section is missing", null);
            child = section.createSection(key);
        }
        return new ConfigReader(child, path + key + ".", problems);
    }

    /** One reader for each sub-section of {@code key}, in file order. */
    public List<ConfigReader> children(String key) {
        ConfigReader parent = child(key);
        return parent.section.getKeys(false).stream().map(parent::child).toList();
    }

    /** Reports a rule that needs more than one value, for example "requires an unknown node". */
    public void reject(String key, String reason) {
        problem(key, reason, null);
    }

    /** Fails with the problems of all files together. */
    public static void throwIfInvalid(List<ConfigReader> files) throws InvalidConfigurationException {
        List<String> all = files.stream().flatMap(file -> file.problems.stream()).toList();
        if (!all.isEmpty()) {
            throw new InvalidConfigurationException(String.join("\n", all));
        }
    }

    private <T> T problem(String key, String reason, T fallback) {
        problems.add(path + key + " " + reason);
        return fallback;
    }
}
