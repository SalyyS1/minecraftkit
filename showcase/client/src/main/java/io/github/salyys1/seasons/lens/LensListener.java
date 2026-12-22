package io.github.salyys1.seasons.lens;

import io.papermc.paper.event.packet.PlayerChunkLoadEvent;
import io.papermc.paper.event.packet.PlayerChunkUnloadEvent;
import java.util.List;
import org.bukkit.Chunk;
import org.bukkit.block.Block;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerChangedWorldEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.event.player.PlayerQuitEvent;

/** Every way a client can lose or replace what we sent it. A teleport shows up here as chunk events. */
final class LensListener implements Listener {

    private final LensService lenses;

    LensListener(LensService lenses) {
        this.lenses = lenses;
    }

    @EventHandler
    void onChunkSent(PlayerChunkLoadEvent event) {
        Chunk chunk = event.getChunk();
        lenses.session(event.getPlayer()).filter(session -> session.world() == event.getWorld())
                .ifPresent(session -> session.chunkSent(chunk.getX(), chunk.getZ()));
    }

    @EventHandler
    void onChunkDropped(PlayerChunkUnloadEvent event) {
        Chunk chunk = event.getChunk();
        lenses.session(event.getPlayer()).filter(session -> session.world() == event.getWorld())
                .ifPresent(session -> session.chunkDropped(chunk.getX(), chunk.getZ()));
    }

    @EventHandler
    void onWorldChange(PlayerChangedWorldEvent event) {
        lenses.forget(event.getPlayer());
    }

    @EventHandler
    void onQuit(PlayerQuitEvent event) {
        lenses.forget(event.getPlayer());
    }

    @EventHandler(priority = EventPriority.MONITOR)
    void onClick(PlayerInteractEvent event) {
        Block clicked = event.getClickedBlock();
        if (clicked != null) {
            lenses.showAgainNextTick(event.getPlayer(), List.of(clicked, clicked.getRelative(event.getBlockFace())));
        }
    }
}
