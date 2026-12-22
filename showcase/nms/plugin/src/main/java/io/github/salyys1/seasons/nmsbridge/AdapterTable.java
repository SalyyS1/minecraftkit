package io.github.salyys1.seasons.nmsbridge;

import java.util.Map;
import java.util.Optional;

/** Which implementation belongs to which Minecraft version. Exact matches only: the nearest version is a guess, not a match. */
final class AdapterTable {

    private static final String PACKAGE = "io.github.salyys1.seasons.nmsbridge.";
    private static final Map<String, String> CLASSES = Map.of(
            "1.21.11", PACKAGE + "v1_21_11.PacketBiomeTinter",
            "26.3", PACKAGE + "v26_3.PacketBiomeTinter");

    private AdapterTable() {
    }

    static Optional<String> classFor(String minecraftVersion) {
        return Optional.ofNullable(CLASSES.get(minecraftVersion));
    }
}
