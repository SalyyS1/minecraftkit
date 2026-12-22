package io.github.salyys1.seasons.core.logic;

import java.io.IOException;
import java.io.Reader;
import java.io.Writer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.Duration;
import java.util.Properties;

/** Keeps the clock in {@code clock.properties}, which has the same format on every platform. */
public final class ClockFile {

    private static final String START = "year-start-epoch-millis";
    private static final String LENGTH = "season-length-seconds";
    private static final long DEFAULT_LENGTH = Duration.ofMinutes(20).toSeconds();

    private final Path file;

    public ClockFile(Path directory) {
        this.file = directory.resolve("clock.properties");
    }

    /** Reads the clock. The first call creates the file with a spring that begins now. */
    public SeasonClock load(long now) throws IOException {
        if (Files.notExists(file)) {
            SeasonClock fresh = new SeasonClock(now, DEFAULT_LENGTH * 1000);
            save(fresh);
            return fresh;
        }
        Properties values = new Properties();
        try (Reader reader = Files.newBufferedReader(file)) {
            values.load(reader);
        }
        try {
            return new SeasonClock(Long.parseLong(values.getProperty(START)), Long.parseLong(values.getProperty(LENGTH)) * 1000);
        } catch (IllegalArgumentException broken) {
            throw new IOException(file + " needs whole numbers for " + START + " and " + LENGTH, broken);
        }
    }

    /** Writes next to the old file and swaps, so a crash never leaves half a file. */
    public void save(SeasonClock clock) throws IOException {
        Properties values = new Properties();
        values.setProperty(START, Long.toString(clock.yearStart()));
        values.setProperty(LENGTH, Long.toString(clock.seasonLength() / 1000));
        Files.createDirectories(file.getParent());
        Path fresh = file.resolveSibling("clock.properties.new");
        try (Writer writer = Files.newBufferedWriter(fresh)) {
            values.store(writer, "SeasonCore clock. Edit while the server is stopped.");
        }
        Files.move(fresh, file, StandardCopyOption.REPLACE_EXISTING);
    }
}
