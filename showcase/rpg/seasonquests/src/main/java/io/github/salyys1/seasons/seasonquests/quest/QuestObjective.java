package io.github.salyys1.seasons.seasonquests.quest;

import java.util.Set;

/**
 * One line of a quest.
 *
 * @param target a mob id or entity type, an item type, a place name, or an NPC id, depending on the type
 */
public record QuestObjective(Type type, String target, int amount) {
    public enum Type {
        KILL,
        /** Items stay in the inventory and are taken when the quest is handed in. */
        COLLECT,
        REACH,
        TALK
    }

    boolean matches(Type happened, Set<String> names) {
        return type == happened && names.contains(target);
    }
}
