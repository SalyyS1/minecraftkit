package io.github.salyys1.seasons.nmsbridge.api;

import java.util.Collection;
import org.bukkit.NamespacedKey;
import org.bukkit.entity.Player;

/**
 * Lets one player see another biome: grass, leaves and water change colour, and rain may become snow.
 * The world keeps its real biome. Paper has no API for this, so each server version brings its own
 * implementation behind this interface. No method or parameter here mentions a server class.
 */
public interface BiomeTinter {

    /** Short name for logs and {@code /tint info}. */
    String name();

    /** False if this implementation can do nothing, so callers can tell the player instead of pretending. */
    boolean works();

    /**
     * Proves at startup that the server internals behave as expected.
     *
     * @throws IllegalStateException if they do not
     */
    void selfTest();

    /** Shows {@code biome} in the given chunks. Chunks that are not loaded are skipped. Main thread only. */
    void show(Player viewer, Collection<ChunkPoint> chunks, NamespacedKey biome);

    /** Shows the real biomes of the given chunks again. Main thread only. */
    void restore(Player viewer, Collection<ChunkPoint> chunks);
}
