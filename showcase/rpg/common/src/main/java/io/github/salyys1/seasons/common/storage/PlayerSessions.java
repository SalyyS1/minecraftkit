package io.github.salyys1.seasons.common.storage;

import io.github.salyys1.seasons.common.task.TaskScheduler;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.BiFunction;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.logging.Level;
import java.util.logging.Logger;
import org.bukkit.entity.Player;

/**
 * Keeps the saved data of online players in memory: loads on join, saves changes on quit, on a timer and on shutdown.
 *
 * <p>A player without a session is still loading, or loading failed. Features must then stay off. Starting with empty
 * data instead would overwrite the real data at the next save.
 */
public final class PlayerSessions<S extends PlayerSessions.Session> {
    /** Data of one player that knows whether it has to be written again. */
    public abstract static class Session {
        private volatile boolean dirty;

        protected final void markDirty() {
            dirty = true;
        }

        boolean takeDirty() {
            boolean wasDirty = dirty;
            dirty = false;
            return wasDirty;
        }
    }

    private final Function<UUID, CompletableFuture<S>> loader;
    private final BiFunction<UUID, S, CompletableFuture<Void>> saver;
    private final Consumer<Player> onLoadFailure;
    private final TaskScheduler tasks;
    private final Logger logger;
    private final Map<UUID, S> online = new ConcurrentHashMap<>();

    /** @param saver must copy what it needs before it returns, because the session keeps changing afterwards */
    public PlayerSessions(
            Function<UUID, CompletableFuture<S>> loader, BiFunction<UUID, S, CompletableFuture<Void>> saver,
            Consumer<Player> onLoadFailure, TaskScheduler tasks, Logger logger) {
        this.loader = loader;
        this.saver = saver;
        this.onLoadFailure = onLoadFailure;
        this.tasks = tasks;
        this.logger = logger;
    }

    /** The session, or null while it is not available. */
    public S getSession(Player player) {
        return online.get(player.getUniqueId());
    }

    public void load(Player player) {
        UUID id = player.getUniqueId();
        loader.apply(id).whenComplete((session, failure) -> {
            if (failure != null) {
                logger.log(Level.SEVERE, "Could not load the data of " + id, failure);
                tasks.run(player, () -> onLoadFailure.accept(player));
                return;
            }
            // The entity scheduler drops this when the player has already left again.
            tasks.run(player, () -> {
                if (player.isConnected()) {
                    online.put(id, session);
                }
            });
        });
    }

    public void unload(Player player) {
        S session = online.remove(player.getUniqueId());
        if (session != null) {
            saveIfChanged(player.getUniqueId(), session);
        }
    }

    public void saveAll() {
        online.forEach(this::saveIfChanged);
    }

    private void saveIfChanged(UUID id, S session) {
        if (session.takeDirty()) {
            saver.apply(id, session).exceptionally(failure -> {
                logger.log(Level.SEVERE, "Could not save the data of " + id + ", trying again later", failure);
                session.markDirty();
                return null;
            });
        }
    }
}
