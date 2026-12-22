package io.github.salyys1.seasons.lens;

import java.util.HashMap;
import java.util.Map;
import org.bukkit.Bukkit;
import org.bukkit.block.data.BlockData;

/** Parsed block data by its text form. The painter knows a few dozen texts, so this stays tiny. Main thread only. */
final class FakeBlocks {

    private static final Map<String, BlockData> PARSED = new HashMap<>();

    private FakeBlocks() {
    }

    static BlockData data(String text) {
        return PARSED.computeIfAbsent(text, Bukkit::createBlockData);
    }
}
