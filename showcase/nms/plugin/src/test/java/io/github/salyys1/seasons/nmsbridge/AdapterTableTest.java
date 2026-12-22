package io.github.salyys1.seasons.nmsbridge;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.github.salyys1.seasons.nmsbridge.api.BiomeTinter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.slf4j.LoggerFactory;

class AdapterTableTest {

    @ParameterizedTest
    @ValueSource(strings = {"1.21.10", "1.21", "26.4", "26.3.1", ""})
    void neverPicksANeighbour(String version) {
        assertEquals(Optional.empty(), AdapterTable.classFor(version));
    }

    /** The names in the table are plain strings, so a renamed class would only fail on a real server. */
    @ParameterizedTest
    @ValueSource(strings = {"1.21.11", "26.3"})
    void everyClassInTheTableExistsInItsModule(String version) {
        String name = AdapterTable.classFor(version).orElseThrow();
        String module = name.split("\\.")[5];
        Path source = Path.of("..", module, "src", "main", "java").resolve(name.replace('.', '/') + ".java");
        assertTrue(Files.isRegularFile(source), source.toString());
    }

    @Test
    void unknownVersionEndsInTheFallback() {
        BiomeTinter tinter = new TinterLoader(LoggerFactory.getLogger("test")).load("1.8.8");
        assertFalse(tinter.works());
    }

    /** Without a server the class cannot link. That must end in the fallback too, not in a crash. */
    @Test
    void implementationThatDoesNotFitEndsInTheFallback() {
        BiomeTinter tinter = new TinterLoader(LoggerFactory.getLogger("test")).load("1.21.11");
        assertFalse(tinter.works());
    }
}
