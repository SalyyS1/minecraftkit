package io.github.salyys1.seasons.seasonquests.api;

import org.bukkit.entity.Player;
import org.bukkit.event.HandlerList;
import org.bukkit.event.player.PlayerEvent;

/** Fired after a quest was handed in and its reward was given. */
public final class QuestFinishEvent extends PlayerEvent {
    private static final HandlerList HANDLERS = new HandlerList();

    private final String questId;

    public QuestFinishEvent(Player player, String questId) {
        super(player);
        this.questId = questId;
    }

    public String questId() {
        return questId;
    }

    @Override
    public HandlerList getHandlers() {
        return HANDLERS;
    }

    public static HandlerList getHandlerList() {
        return HANDLERS;
    }
}
