package io.github.salyys1.seasons.seasonquests;

import io.github.salyys1.seasons.common.mob.Mobs;
import io.github.salyys1.seasons.seasonquests.player.Journals;
import io.github.salyys1.seasons.seasonquests.quest.Objective;
import io.github.salyys1.seasons.seasonquests.ui.QuestDialogs;
import io.github.salyys1.seasons.seasonquests.ui.Tracker;
import io.github.salyys1.seasons.seasonquests.world.Npcs;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.entity.EntityDeathEvent;
import org.bukkit.event.player.PlayerInteractEntityEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.inventory.EquipmentSlot;

/** Turns kills and NPC clicks into quest progress. */
record QuestListener(Journals journals, QuestDialogs dialogs, Tracker tracker) implements Listener {
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onDeath(EntityDeathEvent event) {
        if (event.getEntity().getKiller() == null) {
            return;
        }
        // A custom zombie counts for its own id and for "zombie", so quests work with and without SeasonBlades.
        Set<String> names = new HashSet<>();
        names.add(event.getEntityType().name().toLowerCase(Locale.ROOT));
        String custom = Mobs.idOf(event.getEntity());
        if (custom != null) {
            names.add(custom);
        }
        journals.count(event.getEntity().getKiller(), Objective.Type.KILL, names);
    }

    @EventHandler
    public void onClick(PlayerInteractEntityEvent event) {
        String npc = Npcs.idOf(event.getRightClicked());
        // One click sends this event for each hand.
        if (npc != null && event.getHand() == EquipmentSlot.HAND) {
            event.setCancelled(true);
            dialogs.talk(event.getPlayer(), npc);
        }
    }

    @EventHandler
    public void onQuit(PlayerQuitEvent event) {
        tracker.forget(event.getPlayer());
    }
}
