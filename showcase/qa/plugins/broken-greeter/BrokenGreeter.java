package io.github.salyys1.seasons.brokengreeter;

import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.event.player.PlayerMoveEvent;
import org.bukkit.plugin.java.JavaPlugin;

/** Broken on purpose: three classic mistakes that a compiler and a quick manual test do not show. */
public final class BrokenGreeter extends JavaPlugin implements Listener {
    @Override
    public void onEnable() {
        getServer().getPluginManager().registerEvents(this, this);
    }

    /** Mistake 1: a slow "database" call on the main thread freezes the server for everybody. */
    @EventHandler(priority = EventPriority.LOW)
    public void loadProfile(PlayerJoinEvent event) throws InterruptedException {
        Thread.sleep(400);
    }

    /** Mistake 2: one more listener for every join, and nobody ever unregisters it. */
    @EventHandler
    public void trackPlayer(PlayerJoinEvent event) {
        getServer().getPluginManager().registerEvents(new StepCounter(event.getPlayer()), this);
    }

    /** Mistake 3: config.yml does not exist, so getString returns null and the greeting never arrives. */
    @EventHandler(priority = EventPriority.HIGH)
    public void greet(PlayerJoinEvent event) {
        event.getPlayer().sendPlainMessage(getConfig().getString("welcome").replace("%player%", event.getPlayer().getName()));
    }

    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        sender.sendPlainMessage("It is some season here.");
        return true;
    }

    private static final class StepCounter implements Listener {
        private final Player player;
        private int steps;

        StepCounter(Player player) {
            this.player = player;
        }

        @EventHandler
        public void onMove(PlayerMoveEvent event) {
            if (event.getPlayer() == player && event.hasChangedBlock()) {
                steps++;
            }
        }
    }
}
