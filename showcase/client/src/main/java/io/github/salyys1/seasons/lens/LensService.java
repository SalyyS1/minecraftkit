package io.github.salyys1.seasons.lens;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.bukkit.Chunk;
import org.bukkit.ChunkSnapshot;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.entity.Player;
import org.bukkit.plugin.Plugin;
import org.bukkit.scheduler.BukkitScheduler;

/** Owns the sessions and moves work between the main thread and the scan threads. */
final class LensService {

    private final Plugin plugin;
    private final BukkitScheduler scheduler;
    private final LensSettings settings;
    private final ChunkScanner scanner = new ChunkScanner(new RoleTable());
    private final Map<UUID, LensSession> sessions = new HashMap<>();
    private long tick;

    LensService(Plugin plugin, LensSettings settings) {
        this.plugin = plugin;
        this.scheduler = plugin.getServer().getScheduler();
        this.settings = settings;
    }

    void start() {
        scheduler.runTaskTimer(plugin, this::tick, 1, 1);
    }

    Optional<LensSession> session(Player viewer) {
        return Optional.ofNullable(sessions.get(viewer.getUniqueId()));
    }

    void show(Player viewer, Season season) {
        sessions.computeIfAbsent(viewer.getUniqueId(), id -> new LensSession(viewer, settings))
                .change(season, settings.hologram() ? new SeasonHologram(plugin, viewer, season) : null);
    }

    /** Wipes back to the real world. Returns false if the player had no lens. */
    boolean hide(Player viewer) {
        Optional<LensSession> session = session(viewer).filter(open -> open.season() != null);
        session.ifPresent(open -> open.change(null, null));
        return session.isPresent();
    }

    /** Ends a session whose client has already dropped the world. */
    void forget(Player viewer) {
        LensSession session = sessions.remove(viewer.getUniqueId());
        if (session != null) {
            session.close();
        }
    }

    void stop() {
        sessions.values().forEach(LensSession::restoreNow);
        sessions.clear();
    }

    void showAgainNextTick(Player viewer, List<Block> blocks) {
        scheduler.runTask(plugin, () -> session(viewer).ifPresent(session -> blocks.forEach(session::showAgain)));
    }

    private void tick() {
        tick++;
        sessions.values().removeIf(session -> !session.tick(tick));
        sessions.values().forEach(this::scanSome);
    }

    private void scanSome(LensSession session) {
        World world = session.world();
        int generation = session.generation();
        Season season = session.season();
        for (long key : session.takeWaiting(settings.snapshotsPerTick())) {
            Chunk chunk = world.getChunkAt(LensSession.chunkX(key), LensSession.chunkZ(key));
            ChunkSnapshot snapshot = chunk.getChunkSnapshot(false, false, false);
            scheduler.runTaskAsynchronously(plugin, () -> {
                List<Change> changes = scanner.scan(snapshot, season, world.getMinHeight(), world.getMaxHeight());
                scheduler.runTask(plugin, () -> session.accept(generation, key, changes));
            });
        }
    }
}
