package io.github.salyys1.seasons.seasonblades.api;

import org.bukkit.entity.Player;
import org.bukkit.event.HandlerList;
import org.bukkit.event.player.PlayerEvent;

/** Fired after a player reached a new level. Several levels at once fire one event. */
public final class BladeLevelUpEvent extends PlayerEvent {
    private static final HandlerList HANDLERS = new HandlerList();

    private final int oldLevel;
    private final int newLevel;

    public BladeLevelUpEvent(Player player, int oldLevel, int newLevel) {
        super(player);
        this.oldLevel = oldLevel;
        this.newLevel = newLevel;
    }

    public int oldLevel() {
        return oldLevel;
    }

    public int newLevel() {
        return newLevel;
    }

    @Override
    public HandlerList getHandlers() {
        return HANDLERS;
    }

    public static HandlerList getHandlerList() {
        return HANDLERS;
    }
}
