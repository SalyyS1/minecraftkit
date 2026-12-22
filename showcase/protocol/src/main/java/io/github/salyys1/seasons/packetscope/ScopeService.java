package io.github.salyys1.seasons.packetscope;

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerQuitEvent;

/** Which player has which tool open. Main thread only. */
final class ScopeService implements Listener {

    private record Scope(Player viewer, TrafficMeter meter, PacketFilter filter, Sidebar sidebar) {
    }

    private final PacketNames names;
    private final Map<UUID, Scope> scopes = new HashMap<>();
    private final Map<UUID, GlowOutlines> outlines = new HashMap<>();

    ScopeService(PacketNames names) {
        this.names = names;
    }

    /** Opens the sidebar, or changes the filter if it is open already. */
    void watch(Player viewer, PacketFilter filter) {
        scopes.compute(viewer.getUniqueId(), (id, open) -> {
            if (open != null) {
                return new Scope(viewer, open.meter, filter, open.sidebar);
            }
            TrafficMeter meter = new TrafficMeter();
            Taps.install(viewer, names, meter);
            return new Scope(viewer, meter, filter, new Sidebar(viewer));
        });
    }

    boolean stopWatching(Player viewer) {
        Scope scope = scopes.remove(viewer.getUniqueId());
        if (scope == null) {
            return false;
        }
        Taps.uninstall(viewer);
        scope.sidebar.remove();
        return true;
    }

    /** Returns true if the outlines are on now. */
    boolean toggleOutlines(Player viewer) {
        GlowOutlines open = outlines.remove(viewer.getUniqueId());
        if (open != null) {
            open.remove();
            return false;
        }
        outlines.put(viewer.getUniqueId(), new GlowOutlines(viewer));
        return true;
    }

    void everySecond() {
        for (Scope scope : scopes.values()) {
            scope.meter.closeSecond();
            scope.sidebar.show(scope.meter, scope.filter);
        }
    }

    void refreshOutlines() {
        outlines.values().forEach(GlowOutlines::refresh);
    }

    void stop() {
        scopes.values().stream().map(Scope::viewer).toList().forEach(this::stopWatching);
        outlines.values().forEach(GlowOutlines::remove);
        outlines.clear();
    }

    /** The connection is gone, and with it the pipeline, the scoreboard and the outlines. */
    @EventHandler
    void onQuit(PlayerQuitEvent event) {
        scopes.remove(event.getPlayer().getUniqueId());
        outlines.remove(event.getPlayer().getUniqueId());
    }
}
