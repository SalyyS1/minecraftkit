package io.github.salyys1.seasons.common.storage;

import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.event.player.PlayerQuitEvent;

/** Opens and closes the session of each player. */
public record SessionListener(PlayerSessions<?> sessions) implements Listener {
    @EventHandler
    public void onJoin(PlayerJoinEvent event) {
        sessions.load(event.getPlayer());
    }

    /** Last, so that every other quit handler can still change the data. */
    @EventHandler(priority = EventPriority.MONITOR)
    public void onQuit(PlayerQuitEvent event) {
        sessions.unload(event.getPlayer());
    }
}
