package io.github.salyys1.seasons.greeter;

import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.NamespacedKey;
import org.bukkit.World;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.plugin.java.JavaPlugin;

/** The well-behaved plugin of the QA demo: one listener, state cleaned on quit, nothing slow on the main thread. */
public final class SeasonGreeter extends JavaPlugin implements Listener {
    private enum Season {
        SPRING(0xF29BB2), SUMMER(0x1FA7A0), AUTUMN(0xD9662B), WINTER(0x7FB7E6);

        final TextColor color;

        Season(int rgb) {
            color = TextColor.color(rgb);
        }

        static Season of(World world) {
            for (Season s : values()) {
                if (world.getKey().getKey().contains(s.name().toLowerCase(java.util.Locale.ROOT))) {
                    return s;
                }
            }
            return SPRING;
        }
    }

    private final Set<UUID> greeted = new HashSet<>();
    private NamespacedKey petals;

    @Override
    public void onEnable() {
        petals = new NamespacedKey(this, "petals");
        getServer().getPluginManager().registerEvents(this, this);
    }

    @EventHandler
    public void onJoin(PlayerJoinEvent event) {
        Player player = event.getPlayer();
        if (!greeted.add(player.getUniqueId())) {
            return;
        }
        int count = player.getPersistentDataContainer().getOrDefault(petals, PersistentDataType.INTEGER, 0) + 1;
        player.getPersistentDataContainer().set(petals, PersistentDataType.INTEGER, count);
        player.sendMessage(Component.text("Welcome, " + player.getName() + "! Petals: " + count, Season.of(player.getWorld()).color));
    }

    @EventHandler
    public void onQuit(PlayerQuitEvent event) {
        greeted.remove(event.getPlayer().getUniqueId());
    }

    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (sender instanceof Player player) {
            Season season = Season.of(player.getWorld());
            player.sendMessage(Component.text("It is " + season.name().toLowerCase(java.util.Locale.ROOT) + " here.", season.color));
        } else {
            sender.sendMessage("Only players have a season.");
        }
        return true;
    }
}
