package io.github.salyys1.seasons.common;

import org.bukkit.NamespacedKey;

/** Persistent-data keys that both plugins agree on. They are the only coupling between their mobs. */
public final class PluginKeys {
    public static final String NAMESPACE = "seasons";

    /** String on a living entity: the custom mob id, for example {@code frost_wisp}. */
    public static final NamespacedKey MOB_ID = new NamespacedKey(NAMESPACE, "mob_id");
    /** Double on a living entity: defence used by the SeasonBlades damage formula. */
    public static final NamespacedKey DEFENSE = new NamespacedKey(NAMESPACE, "defense");
    /** String on an item: the season of a SeasonBlades weapon. */
    public static final NamespacedKey WEAPON = new NamespacedKey(NAMESPACE, "weapon");
    /** String on a mannequin: the SeasonQuests NPC id. */
    public static final NamespacedKey NPC = new NamespacedKey(NAMESPACE, "npc");

    private PluginKeys() {
    }
}
