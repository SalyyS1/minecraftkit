package io.github.salyys1.seasons.lens;

import io.papermc.paper.math.BlockPosition;
import io.papermc.paper.math.Position;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.block.data.BlockData;
import org.bukkit.entity.Player;

/**
 * Everything one viewer currently sees that is not real. Main thread only.
 *
 * <p>A chunk is <em>waiting</em> until its scan is queued, <em>scanning</em> until the result is back,
 * and after that its changes sit in the wipe until the circle reaches them.
 */
final class LensSession {

    /** A fake block together with the real type it covers, to notice when the world changed underneath. */
    private record Shown(Material real, BlockData fake) {
    }

    private static final int SPARKS_PER_TICK = 24;

    private final Player viewer;
    private final World world;
    private final LensSettings settings;
    private final ShownBlocks<Shown> shown = new ShownBlocks<>();
    private final Set<Long> covered = new HashSet<>();
    private final Set<Long> waiting = new HashSet<>();
    private final Set<Long> scanning = new HashSet<>();
    private Season season;
    private SeasonHologram hologram;
    private Wipe wipe;
    private int generation;
    private long viewerChunk;

    LensSession(Player viewer, LensSettings settings) {
        this.viewer = viewer;
        this.world = viewer.getWorld();
        this.settings = settings;
    }

    Player viewer() {
        return viewer;
    }

    World world() {
        return world;
    }

    Season season() {
        return season;
    }

    int shownBlocks() {
        return shown.size();
    }

    /** Raised whenever the season changes; scan results of an older generation are thrown away. */
    int generation() {
        return generation;
    }

    /** Starts a wipe from the viewer to another season, or back to the real world if {@code next} is null. */
    void change(Season next, SeasonHologram nextHologram) {
        generation++;
        season = next;
        replaceHologram(nextHologram);
        Location origin = viewer.getLocation();
        wipe = new Wipe(origin.getX(), origin.getZ(), settings.wipeSpeed());
        covered.clear();
        waiting.clear();
        scanning.clear();
        if (next == null) {
            shown.chunkKeys().forEach(key -> wipe.add(shown.undo(key)));
        } else {
            coverChunksAround();
            shown.chunkKeys().stream().filter(key -> !covered.contains(key)).forEach(key -> wipe.add(shown.undo(key)));
        }
    }

    private void replaceHologram(SeasonHologram next) {
        if (hologram != null) {
            hologram.remove();
        }
        hologram = next;
    }

    /** One tick of work. Returns false when nothing fake is left and the session can go. */
    boolean tick(long tick) {
        if (season != null) {
            followViewer();
            if (tick % 4 == 0) {
                SeasonWeather.drift(viewer, season);
            }
        }
        if (hologram != null) {
            if (hologram.isOutOfReach(viewer)) {
                replaceHologram(null);
            } else if (tick % SeasonHologram.QUARTER_TURN == 0) {
                hologram.turn();
            }
        }
        send(wipe.advance(scannedDistance(), settings.changesPerTick()));
        return season != null || !wipe.isEmpty();
    }

    private void followViewer() {
        Location at = viewer.getLocation();
        if (ShownBlocks.chunkKey(at.getBlockX() >> 4, at.getBlockZ() >> 4) != viewerChunk) {
            coverChunksAround();
        }
    }

    private void coverChunksAround() {
        Location at = viewer.getLocation();
        int centerX = at.getBlockX() >> 4;
        int centerZ = at.getBlockZ() >> 4;
        viewerChunk = ShownBlocks.chunkKey(centerX, centerZ);
        for (int x = centerX - settings.radiusChunks(); x <= centerX + settings.radiusChunks(); x++) {
            for (int z = centerZ - settings.radiusChunks(); z <= centerZ + settings.radiusChunks(); z++) {
                long key = ShownBlocks.chunkKey(x, z);
                if (viewer.isChunkSent(key) && covered.add(key)) {
                    waiting.add(key);
                }
            }
        }
        // One chunk of slack, so walking along a chunk border does not repaint all the time.
        List<Long> left = covered.stream()
                .filter(key -> chunksAway(key, centerX, centerZ) > settings.radiusChunks() + 1).toList();
        for (long key : left) {
            wipe.dropChunk(chunkX(key), chunkZ(key));
            wipe.add(shown.undo(key));
            stopCovering(key);
        }
    }

    private void stopCovering(long key) {
        covered.remove(key);
        waiting.remove(key);
        scanning.remove(key);
    }

    /** The next chunks to scan, nearest first. They count as scanning from now on. */
    List<Long> takeWaiting(int limit) {
        List<Long> next = waiting.stream()
                .sorted(Comparator.comparingDouble(key -> wipe.distanceToChunk(chunkX(key), chunkZ(key))))
                .limit(limit).toList();
        next.forEach(waiting::remove);
        scanning.addAll(next);
        return next;
    }

    /** Queues the result of a scan, plus the way back for blocks that only the previous season had changed. */
    void accept(int scanGeneration, long key, List<Change> changes) {
        if (scanGeneration != generation || !scanning.remove(key)) {
            return;
        }
        Set<Long> painted = new HashSet<>();
        changes.forEach(change -> painted.add(change.packed()));
        wipe.add(changes);
        wipe.add(shown.undo(key).stream().filter(change -> !painted.contains(change.packed())).toList());
    }

    /** The wipe must not run past a chunk that has not been scanned yet, or the ring would have holes. */
    private double scannedDistance() {
        double nearest = Double.MAX_VALUE;
        for (Set<Long> chunks : List.of(waiting, scanning)) {
            for (long key : chunks) {
                nearest = Math.min(nearest, wipe.distanceToChunk(chunkX(key), chunkZ(key)));
            }
        }
        return nearest;
    }

    private void send(List<Change> due) {
        if (due.isEmpty()) {
            return;
        }
        Map<BlockPosition, BlockData> packet = HashMap.newHashMap(due.size());
        int sparkEvery = Math.max(1, due.size() / SPARKS_PER_TICK);
        for (int i = 0; i < due.size(); i++) {
            Change change = due.get(i);
            Block real = world.getBlockAt(change.x(), change.y(), change.z());
            packet.put(Position.block(change.x(), change.y(), change.z()), apply(change, real));
            if (i % sparkEvery == 0) {
                SeasonWeather.spark(viewer, season, real.getLocation().add(0.5, 1.1, 0.5));
            }
        }
        viewer.sendMultiBlockChange(packet);
    }

    /** Records the change and returns what the client should show. */
    private BlockData apply(Change change, Block real) {
        if (change.fake() == null) {
            shown.remove(change.x(), change.y(), change.z());
            return real.getBlockData();
        }
        BlockData fake = FakeBlocks.data(change.fake());
        shown.put(change.x(), change.y(), change.z(), new Shown(real.getType(), fake));
        return fake;
    }

    /** The server answers a click with the real block. Shows the fake one again unless the real one changed. */
    void showAgain(Block block) {
        Shown entry = shown.get(block.getX(), block.getY(), block.getZ());
        if (entry == null) {
            return;
        }
        if (block.getType() == entry.real()) {
            viewer.sendBlockChange(block.getLocation(), entry.fake());
        } else {
            shown.remove(block.getX(), block.getY(), block.getZ());
        }
    }

    /** The client received a fresh, real copy of this chunk. */
    void chunkSent(int chunkX, int chunkZ) {
        chunkDropped(chunkX, chunkZ);
        Location at = viewer.getLocation();
        long key = ShownBlocks.chunkKey(chunkX, chunkZ);
        if (season != null && chunksAway(key, at.getBlockX() >> 4, at.getBlockZ() >> 4) <= settings.radiusChunks()) {
            covered.add(key);
            waiting.add(key);
        }
    }

    /** The client threw this chunk away, and all fake blocks with it. */
    void chunkDropped(int chunkX, int chunkZ) {
        long key = ShownBlocks.chunkKey(chunkX, chunkZ);
        stopCovering(key);
        shown.forgetChunk(key);
        wipe.dropChunk(chunkX, chunkZ);
    }

    /** Shows the whole real world again at once. Used when the plugin stops and no later tick will come. */
    void restoreNow() {
        season = null;
        replaceHologram(null);
        shown.chunkKeys().forEach(key -> send(shown.undo(key)));
    }

    /** The client already forgot everything (quit or other world); only the hologram is ours to remove. */
    void close() {
        replaceHologram(null);
        generation++;
    }

    private static int chunksAway(long key, int x, int z) {
        return Math.max(Math.abs(chunkX(key) - x), Math.abs(chunkZ(key) - z));
    }

    static int chunkX(long key) {
        return (int) key;
    }

    static int chunkZ(long key) {
        return (int) (key >> 32);
    }
}
