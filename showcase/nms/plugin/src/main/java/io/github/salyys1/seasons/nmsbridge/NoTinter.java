package io.github.salyys1.seasons.nmsbridge;

import io.github.salyys1.seasons.nmsbridge.api.BiomeTinter;
import io.github.salyys1.seasons.nmsbridge.api.ChunkPoint;
import java.util.Collection;
import org.bukkit.NamespacedKey;
import org.bukkit.entity.Player;

/** Fallback for unknown servers: changes nothing and says so. Season weather still works, because it is plain API. */
final class NoTinter implements BiomeTinter {

    @Override
    public String name() {
        return "fallback (no biome colours)";
    }

    @Override
    public boolean works() {
        return false;
    }

    @Override
    public void selfTest() {
        // Nothing that could be wrong.
    }

    @Override
    public void show(Player viewer, Collection<ChunkPoint> chunks, NamespacedKey biome) {
        // Not possible without internals.
    }

    @Override
    public void restore(Player viewer, Collection<ChunkPoint> chunks) {
        // Nothing was shown.
    }
}
