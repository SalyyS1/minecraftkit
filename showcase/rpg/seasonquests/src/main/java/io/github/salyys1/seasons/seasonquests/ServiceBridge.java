package io.github.salyys1.seasons.seasonquests;

import io.github.salyys1.seasons.seasonblades.api.SeasonBladesApi;
import net.kyori.adventure.key.Key;
import org.bukkit.Server;
import org.bukkit.entity.Player;

/** Looks the service up for every call, because a reload of SeasonBlades registers a new one. */
record ServiceBridge(Server server) implements BladesBridge {
    @Override
    public boolean isPresent() {
        return server.getServicesManager().isProvidedFor(SeasonBladesApi.class);
    }

    @Override
    public void addExperience(Player player, int amount, String reason) {
        SeasonBladesApi api = server.getServicesManager().load(SeasonBladesApi.class);
        if (api != null && amount > 0) {
            api.addExperience(player, amount, Key.key("seasonquests", reason));
        }
    }
}
