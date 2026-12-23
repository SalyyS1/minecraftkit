package io.github.salyys1.seasons.common.task;

import io.papermc.paper.threadedregions.scheduler.ScheduledTask;
import java.util.function.Consumer;
import java.util.function.IntPredicate;
import org.bukkit.Location;
import org.bukkit.entity.Entity;
import org.bukkit.plugin.Plugin;

/**
 * Every timer of both plugins goes through here.
 *
 * <p>It uses Paper's entity, region and global schedulers. On Paper they all run on the main thread; the point is that
 * each call already names the owner of the state it touches. All delays are in ticks.
 */
public final class TaskScheduler {
    private final Plugin plugin;

    public TaskScheduler(Plugin plugin) {
        this.plugin = plugin;
    }

    /** Runs once with the entity. Skipped when the entity is gone by then. */
    public void runLater(Entity owner, long delay, Runnable action) {
        owner.getScheduler().runDelayed(plugin, task -> action.run(), null, Math.max(1, delay));
    }

    /** Runs on the entity's thread as soon as possible; safe to call from any thread. */
    public void run(Entity owner, Runnable action) {
        owner.getScheduler().run(plugin, task -> action.run(), null);
    }

    public void runLater(Location owner, long delay, Runnable action) {
        plugin.getServer().getRegionScheduler().runDelayed(plugin, owner, task -> action.run(), Math.max(1, delay));
    }

    /**
     * Calls {@code step} with 0, 1, 2, ... until it returns false. Stops by itself when the entity is removed.
     */
    public void runTimer(Entity owner, long period, IntPredicate step) {
        owner.getScheduler().runAtFixedRate(plugin, countRuns(step), null, 1, period);
    }

    public void runTimer(Location owner, long period, IntPredicate step) {
        plugin.getServer().getRegionScheduler().runAtFixedRate(plugin, owner, countRuns(step), 1, period);
    }

    /** A timer for the whole server, for example an autosave. */
    public ScheduledTask runGlobalTimer(long period, Runnable action) {
        return plugin.getServer().getGlobalRegionScheduler()
                .runAtFixedRate(plugin, task -> action.run(), period, period);
    }

    /** File and network work. The action must not touch the game. */
    public void runAsync(Runnable action) {
        plugin.getServer().getAsyncScheduler().runNow(plugin, task -> action.run());
    }

    private static Consumer<ScheduledTask> countRuns(IntPredicate step) {
        int[] count = {0};
        return task -> {
            if (!step.test(count[0]++)) {
                task.cancel();
            }
        };
    }
}
