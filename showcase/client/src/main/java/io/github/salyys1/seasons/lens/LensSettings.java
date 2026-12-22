package io.github.salyys1.seasons.lens;

import org.bukkit.configuration.ConfigurationSection;

record LensSettings(int radiusChunks, double wipeSpeed, int changesPerTick, int snapshotsPerTick, boolean hologram) {

    static LensSettings read(ConfigurationSection config) {
        return new LensSettings(
                Math.clamp(config.getInt("radius-chunks"), 1, 12),
                Math.clamp(config.getDouble("wipe-blocks-per-tick"), 0.1, 16),
                Math.clamp(config.getInt("max-block-changes-per-tick"), 50, 10_000),
                Math.clamp(config.getInt("max-chunk-snapshots-per-tick"), 1, 16),
                config.getBoolean("hologram"));
    }
}
