package io.github.salyys1.seasons.seasonblades.api;

import net.kyori.adventure.key.Key;
import org.bukkit.entity.Player;

/**
 * Public service of SeasonBlades. Get it from Bukkit's {@code ServicesManager}. Call it on the player's thread.
 */
public interface SeasonBladesApi {
    /** The player's level, or 0 while the profile is still loading. */
    int level(Player player);

    /**
     * Gives experience and handles level-ups.
     *
     * @param source what the experience is for, for example {@code seasonquests:quest}
     * @return false if nothing was given because the profile has not loaded
     */
    boolean addExperience(Player player, int amount, Key source);
}
