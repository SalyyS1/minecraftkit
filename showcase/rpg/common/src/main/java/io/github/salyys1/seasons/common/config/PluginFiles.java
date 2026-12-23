package io.github.salyys1.seasons.common.config;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import org.bukkit.configuration.InvalidConfigurationException;
import org.bukkit.configuration.file.YamlConfiguration;
import org.bukkit.plugin.java.JavaPlugin;

/** Loads YAML files from the plugin folder and writes the bundled default the first time. */
public final class PluginFiles {
    private final JavaPlugin plugin;

    public PluginFiles(JavaPlugin plugin) {
        this.plugin = plugin;
    }

    /** The admin's file. It is created from the bundled default when missing and never rewritten, so comments survive. */
    public YamlConfiguration load(String name) throws IOException, InvalidConfigurationException {
        Path file = plugin.getDataPath().resolve(name);
        if (Files.notExists(file)) {
            plugin.saveResource(name, false);
        }
        YamlConfiguration config = new YamlConfiguration();
        try (Reader reader = Files.newBufferedReader(file)) {
            config.load(reader);
        }
        return config;
    }

    public YamlConfiguration loadBundled(String name) throws IOException, InvalidConfigurationException {
        YamlConfiguration config = new YamlConfiguration();
        try (InputStream stream = plugin.getResource(name)) {
            if (stream == null) {
                throw new IOException("The jar has no " + name);
            }
            config.load(new InputStreamReader(stream, StandardCharsets.UTF_8));
        }
        return config;
    }

    /** Replaces a file in one step, so a crash leaves either the old or the new version. Call off the main thread. */
    public static void replace(Path file, String content) throws IOException {
        Files.createDirectories(file.getParent());
        Path temporary = file.resolveSibling(file.getFileName() + ".tmp");
        Files.writeString(temporary, content);
        Files.move(temporary, file, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
    }
}
