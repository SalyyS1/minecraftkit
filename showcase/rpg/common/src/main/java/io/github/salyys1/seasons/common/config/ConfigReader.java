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
    public String getId() {
        return section.getName();
    }

    public boolean has(String key) {
        return section.isSet(key);
    }

    public double readDouble(String key, double min, double max) {
        if (!section.isDouble(key) && !section.isInt(key)) {
            return addProblem(key, "needs a number", min);
        }
        double value = section.getDouble(key);
        if (!(value >= min && value <= max)) {
            return addProblem(key, "must be between " + min + " and " + max + ", found " + value, min);
        }
        return value;
    }

    public int readInt(String key, int min, int max) {
        if (!section.isInt(key)) {
            return addProblem(key, "needs a whole number", min);
        }
        return (int) readDouble(key, min, max);
    }

    public String readText(String key) {
        String value = section.getString(key);
        return value == null || value.isBlank() ? addProblem(key, "is missing", "") : value;
    }

    public String readText(String key, String fallback) {
        return has(key) ? readText(key) : fallback;
    }

    public List<String> readTexts(String key) {
        return List.copyOf(section.getStringList(key));
    }

    public boolean readBoolean(String key, boolean fallback) {
        if (has(key) && !section.isBoolean(key)) {
            return addProblem(key, "must be true or false", fallback);
        }
        return section.getBoolean(key, fallback);
    }

    public <E extends Enum<E>> E readEnum(String key, Class<E> type) {
        String value = readText(key);
        E[] options = type.getEnumConstants();
        for (E option : options) {
            if (option.name().equalsIgnoreCase(value)) {
                return option;
            }
        }
        String hint = options.length <= 12 ? "one of " + Arrays.toString(options) : "a valid " + type.getSimpleName();
        return addProblem(key, "must be " + hint + ", found '" + value + "'", options[0]);
    }

    public ConfigReader getSection(String key) {
        ConfigurationSection child = section.getConfigurationSection(key);
        if (child == null) {
            addProblem(key, "section is missing", null);
            child = section.createSection(key);
        }
        return new ConfigReader(child, path + key + ".", problems);
    }

    /** One reader for each sub-section of {@code key}, in file order. */
    public List<ConfigReader> getSections(String key) {
        ConfigReader parent = getSection(key);
        return parent.section.getKeys(false).stream().map(parent::getSection).toList();
    }

    /** Reports a rule that needs more than one value, for example "requires an unknown node". */
    public void reject(String key, String reason) {
        addProblem(key, reason, null);
    }

    /** Fails with the problems of all files together. */
    public static void throwIfInvalid(List<ConfigReader> files) throws InvalidConfigurationException {
        List<String> all = files.stream().flatMap(file -> file.problems.stream()).toList();
        if (!all.isEmpty()) {
            throw new InvalidConfigurationException(String.join("\n", all));
        }
    }

    private <T> T addProblem(String key, String reason, T fallback) {
        problems.add(path + key + " " + reason);
        return fallback;
    }
}
