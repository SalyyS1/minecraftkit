package io.github.salyys1.seasons.packetscope;

import java.util.Collections;
import java.util.List;
import java.util.Locale;

/** Numbers as short text. */
final class Readable {

    private static final String BARS = "▁▂▃▄▅▆▇█";

    private Readable() {
    }

    static String bytes(double count) {
        return count < 1000 ? "%.0f B".formatted(count)
                : count < 1_000_000 ? String.format(Locale.ROOT, "%.1f kB", count / 1000)
                : String.format(Locale.ROOT, "%.1f MB", count / 1_000_000);
    }

    static String perSecond(double count) {
        return count < 10 ? String.format(Locale.ROOT, "%.1f/s", count) : "%.0f/s".formatted(count);
    }

    /** A small bar graph in one line of text. The highest value gets the full bar. */
    static String graph(List<Long> values) {
        long highest = values.isEmpty() ? 0 : Collections.max(values);
        StringBuilder graph = new StringBuilder();
        for (long value : values) {
            graph.append(BARS.charAt(highest == 0 ? 0 : (int) (value * (BARS.length() - 1) / highest)));
        }
        return graph.toString();
    }
}
