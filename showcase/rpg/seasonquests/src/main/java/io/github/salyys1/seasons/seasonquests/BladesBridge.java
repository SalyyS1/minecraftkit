package io.github.salyys1.seasons.seasonquests;

import org.bukkit.Server;
import org.bukkit.entity.Player;

/** The optional link to SeasonBlades. Without that plugin, experience rewards are simply not shown or given. */
public interface BladesBridge {
    BladesBridge NONE = new BladesBridge() {
        @Override
        public boolean isPresent() {
            return false;
        }

        @Override
        public void addExperience(Player player, int amount, String reason) {
        }
    };

    boolean isPresent();

    void addExperience(Player player, int amount, String reason);

    static BladesBridge find(Server server) {
        // ServiceBridge mentions SeasonBlades classes. It must not be loaded, not even checked, without that plugin.
        return server.getPluginManager().isPluginEnabled("SeasonBlades") ? new ServiceBridge(server) : NONE;
    }
}
