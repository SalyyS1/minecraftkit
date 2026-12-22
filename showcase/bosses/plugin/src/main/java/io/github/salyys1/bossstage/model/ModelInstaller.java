package io.github.salyys1.bossstage.model;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.jar.JarFile;
import java.util.regex.Pattern;
import java.util.stream.Stream;

/** Puts the boss files where they belong: from the jar into our folder, and the models from there into BetterModel. */
public final class ModelInstaller {
    private static final String CONTENT = "content/";
    /**
     * BetterModel turns only the bone itself for the prefix "h_". Jaw, ears and horns are child bones, so they would
     * stay behind. "hi_" turns the bone together with its children.
     */
    private static final Pattern HEAD = Pattern.compile("\"name\"\\s*:\\s*\"h_([a-z0-9_]+)\"");

    private final Path ownFolder;
    private final Path betterModelFolder;

    public ModelInstaller(Path ownFolder, Path betterModelFolder) {
        this.ownFolder = ownFolder;
        this.betterModelFolder = betterModelFolder;
    }

    /** Copies the files that came with the plugin, but never over a file that is already there. */
    public void unpack(Path pluginJar) throws IOException {
        Files.createDirectories(ownFolder.resolve("bosses"));
        Files.createDirectories(ownFolder.resolve("models"));
        try (JarFile jar = new JarFile(pluginJar.toFile())) {
            for (var entry : jar.stream().filter(file -> file.getName().startsWith(CONTENT) && !file.isDirectory()).toList()) {
                Path target = ownFolder.resolve(entry.getName().substring(CONTENT.length())).normalize();
                if (target.startsWith(ownFolder) && Files.notExists(target)) {
                    try (InputStream data = jar.getInputStream(entry)) {
                        Files.copy(data, target);
                    }
                }
            }
        }
    }

    /** Copies new and changed models to BetterModel and returns how many there were. */
    public int handOver() throws IOException {
        Path target = betterModelFolder.resolve("models");
        Files.createDirectories(target);
        int changed = 0;
        for (Path model : models()) {
            String text = prepare(Files.readString(model));
            Path copy = target.resolve(model.getFileName());
            if (Files.notExists(copy) || !Files.readString(copy).equals(text)) {
                Files.writeString(copy, text, StandardCharsets.UTF_8);
                changed++;
            }
        }
        return changed;
    }

    static String prepare(String model) {
        return HEAD.matcher(model).replaceAll("\"name\":\"hi_$1\"");
    }

    private List<Path> models() throws IOException {
        try (Stream<Path> files = Files.list(ownFolder.resolve("models"))) {
            return files.filter(file -> file.toString().endsWith(".bbmodel")).sorted().toList();
        }
    }
}
