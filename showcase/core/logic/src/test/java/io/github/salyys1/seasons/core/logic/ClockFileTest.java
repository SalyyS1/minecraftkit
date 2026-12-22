package io.github.salyys1.seasons.core.logic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ClockFileTest {

    @TempDir
    Path directory;

    @Test
    void createsAFileThatReadsBackTheSame() throws IOException {
        SeasonClock first = new ClockFile(directory.resolve("new")).load(42_000);
        assertEquals(first, new ClockFile(directory.resolve("new")).load(99_000));
        assertEquals(42_000, first.yearStart());
    }

    @Test
    void saysWhatIsWrongWithABrokenFile() throws IOException {
        Files.writeString(directory.resolve("clock.properties"), "season-length-seconds=soon");
        assertThrows(IOException.class, () -> new ClockFile(directory).load(0));
    }
}
