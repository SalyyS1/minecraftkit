package io.github.salyys1.seasons.nmsbridge;

import io.github.salyys1.seasons.nmsbridge.api.BiomeTinter;
import io.github.salyys1.seasons.nmsbridge.api.ChunkPoint;
import io.papermc.paper.event.packet.PlayerChunkLoadEvent;
import io.papermc.paper.event.packet.PlayerChunkUnloadEvent;
import io.papermc.paper.registry.RegistryAccess;
import io.papermc.paper.registry.RegistryKey;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Consumer;
import org.bukkit.NamespacedKey;
import org.bukkit.WeatherType;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerChangedWorldEvent;
import org.bukkit.event.player.PlayerQuitEvent;

/** Remembers who sees which season and keeps new chunks in the right colour. Knows the interface, never a server class. */
final class TintService implements Listener {

    private static final int CHUNKS_PER_TICK = 4;

    /** @param biome the biome to show, or null while the real colours come back */
    private record Tint(Player viewer, NamespacedKey biome, ChunkWave wave) {
    }

    private final BiomeTinter tinter;
    private final Map<UUID, Tint> tints = new HashMap<>();

    TintService(BiomeTinter tinter) {
        this.tinter = tinter;
    }

    void show(Player viewer, Season season) {
        tints.put(viewer.getUniqueId(), new Tint(viewer, biomeOf(season), waveAround(viewer)));
        if (season == Season.WINTER) {
            viewer.setPlayerWeather(WeatherType.DOWNFALL);
        } else {
            viewer.resetPlayerWeather();
        }
    }

    void clear(Player viewer) {
        viewer.resetPlayerWeather();
        if (tints.containsKey(viewer.getUniqueId())) {
            tints.put(viewer.getUniqueId(), new Tint(viewer, null, waveAround(viewer)));
        }
    }

    private static ChunkWave waveAround(Player viewer) {
        List<ChunkPoint> chunks = viewer.getSentChunkKeys().stream().map(ChunkPoint::ofKey).toList();
        return new ChunkWave(viewer.getX(), viewer.getZ(), chunks);
    }

    private static NamespacedKey biomeOf(Season season) {
        var biomes = RegistryAccess.registryAccess().getRegistry(RegistryKey.BIOME);
        return season.biomes().stream().map(NamespacedKey::fromString).filter(key -> biomes.get(key) != null)
                .findFirst().orElseThrow();
    }

    void tick() {
        tints.values().removeIf(tint -> {
            send(tint, tint.wave.next(CHUNKS_PER_TICK));
            return tint.biome == null && tint.wave.isEmpty();
        });
    }

    private void send(Tint tint, Collection<ChunkPoint> chunks) {
        if (chunks.isEmpty()) {
            return;
        }
        if (tint.biome == null) {
            tinter.restore(tint.viewer, chunks);
        } else {
            tinter.show(tint.viewer, chunks, tint.biome);
        }
    }

    void stop() {
        for (Tint tint : tints.values()) {
            tint.viewer.resetPlayerWeather();
            tinter.restore(tint.viewer, tint.viewer.getSentChunkKeys().stream().map(ChunkPoint::ofKey).toList());
        }
        tints.clear();
    }

    /** A chunk always arrives with its real biome, so it goes back into the queue. */
    @EventHandler
    void onChunkSent(PlayerChunkLoadEvent event) {
        withWave(event.getPlayer(), wave -> wave.add(new ChunkPoint(event.getChunk().getX(), event.getChunk().getZ())));
    }

    @EventHandler
    void onChunkDropped(PlayerChunkUnloadEvent event) {
        withWave(event.getPlayer(), wave -> wave.drop(new ChunkPoint(event.getChunk().getX(), event.getChunk().getZ())));
    }

    private void withWave(Player viewer, Consumer<ChunkWave> action) {
        Optional.ofNullable(tints.get(viewer.getUniqueId())).map(Tint::wave).ifPresent(action);
    }

    @EventHandler
    void onWorldChange(PlayerChangedWorldEvent event) {
        if (tints.remove(event.getPlayer().getUniqueId()) != null) {
            event.getPlayer().resetPlayerWeather();
        }
    }

    @EventHandler
    void onQuit(PlayerQuitEvent event) {
        tints.remove(event.getPlayer().getUniqueId());
    }
}
