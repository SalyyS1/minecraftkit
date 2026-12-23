package io.github.salyys1.bossstage.model;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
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
        return HEAD.matcher(withoutBoxes(model)).replaceAll("\"name\":\"hi_$1\"");
    }

    /**
     * Leaves out the bones "hitbox" and "b_...". The hidden golem is the hitbox here. BetterModel 2.2.0 would put an armour
     * stand beside it, and now and then its data reached a player before BetterModel had disguised it: "Network Protocol Error".
     */
    private static String withoutBoxes(String model) {
        JsonObject root = JsonParser.parseString(model).getAsJsonObject();
        if (!(root.get("outliner") instanceof JsonArray outliner)) {
            return model;
        }
        Map<String, String> names = new HashMap<>();              // Blockbench 5 keeps the names in a list of their own
        if (root.get("groups") instanceof JsonArray groups) {
            groups.forEach(each -> names.put(text(each.getAsJsonObject(), "uuid"), text(each.getAsJsonObject(), "name")));
        }
        Set<String> cubes = new HashSet<>();
        boolean found = dropBoxes(outliner, names, cubes);
        if (!found) {
            return model;
        }
        JsonArray kept = new JsonArray();
        for (JsonElement cube : root.getAsJsonArray("elements")) {
            if (!cubes.contains(cube.getAsJsonObject().get("uuid").getAsString())) {
                kept.add(cube);
            }
        }
        root.add("elements", kept);
        return root.toString();
    }

    private static String text(JsonObject json, String key) {
        return json.has(key) ? json.get(key).getAsString() : "";
    }

    private static boolean dropBoxes(JsonArray nodes, Map<String, String> names, Set<String> cubes) {
        boolean found = false;
        for (var each = nodes.iterator(); each.hasNext(); ) {
            if (!(each.next() instanceof JsonObject group)) {
                continue;
            }
            String name = group.has("name") ? text(group, "name") : names.getOrDefault(text(group, "uuid"), "");
            if (name.equals("hitbox") || name.startsWith("b_")) {
                group.getAsJsonArray("children").forEach(child -> {
                    if (child.isJsonPrimitive()) {
                        cubes.add(child.getAsString());
                    }
                });
                each.remove();
                found = true;
            } else if (group.has("children")) {
                found |= dropBoxes(group.getAsJsonArray("children"), names, cubes);
            }
        }
        return found;
    }

    private List<Path> models() throws IOException {
        try (Stream<Path> files = Files.list(ownFolder.resolve("models"))) {
            return files.filter(file -> file.toString().endsWith(".bbmodel")).sorted().toList();
        }
    }
}
