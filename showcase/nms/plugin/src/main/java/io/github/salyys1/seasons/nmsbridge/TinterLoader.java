package io.github.salyys1.seasons.nmsbridge;

import io.github.salyys1.seasons.nmsbridge.api.BiomeTinter;
import java.util.Optional;
import org.slf4j.Logger;

/** Picks, loads and checks the implementation. Every failure ends in the fallback with one clear line in the log. */
final class TinterLoader {

    private final Logger log;

    TinterLoader(Logger log) {
        this.log = log;
    }

    BiomeTinter load(String minecraftVersion) {
        Optional<String> className = AdapterTable.classFor(minecraftVersion);
        if (className.isEmpty()) {
            log.warn("Minecraft {} is not supported, biome colours stay off", minecraftVersion);
            return new NoTinter();
        }
        try {
            // Loaded by name, so a server never links classes that were compiled for another version.
            BiomeTinter tinter = (BiomeTinter) Class.forName(className.get()).getDeclaredConstructor().newInstance();
            tinter.selfTest();
            log.info("Using {} for Minecraft {}", tinter.name(), minecraftVersion);
            return tinter;
        } catch (ReflectiveOperationException | LinkageError | RuntimeException problem) {
            log.error("The implementation for Minecraft {} does not fit this server build, biome colours stay off", minecraftVersion, problem);
            return new NoTinter();
        }
    }
}
