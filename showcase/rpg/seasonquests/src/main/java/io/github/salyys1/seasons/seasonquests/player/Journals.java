package io.github.salyys1.seasons.seasonquests.player;

import io.github.salyys1.seasons.common.storage.PlayerSessions;
import io.github.salyys1.seasons.common.text.Messages;
import io.github.salyys1.seasons.seasonquests.BladesBridge;
import io.github.salyys1.seasons.seasonquests.api.QuestFinishEvent;
import io.github.salyys1.seasons.seasonquests.quest.Objective;
import io.github.salyys1.seasons.seasonquests.quest.Quest;
import io.github.salyys1.seasons.seasonquests.quest.QuestBook;
import io.github.salyys1.seasons.seasonquests.quest.QuestLog.Status;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Set;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.minimessage.tag.resolver.TagResolver;
import net.kyori.adventure.title.Title;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;

/** Connects the quest rules to real players: inventories, rewards, sounds and messages. */
public final class Journals {
    private final PlayerSessions<Journal> sessions;
    private final QuestBook book;
    private final Messages messages;
    private final BladesBridge blades;
    private final ZoneId zone;

    public Journals(PlayerSessions<Journal> sessions, QuestBook book, Messages messages, BladesBridge blades, ZoneId zone) {
        this.sessions = sessions;
        this.book = book;
        this.messages = messages;
        this.blades = blades;
        this.zone = zone;
    }

    /** The journal on today's date, or null while it is loading. */
    public Journal of(Player player) {
        Journal journal = sessions.of(player);
        if (journal != null) {
            long today = LocalDate.now(zone).toEpochDay();
            if (journal.log().startDay(today, book.dailyOffer(today), book)) {
                journal.changed();
            }
        }
        return journal;
    }

    /** Active quests that still exist, in the order of the config file. */
    public List<Quest> active(Journal journal) {
        List<Quest> quests = new ArrayList<>(book.all());
        quests.removeIf(quest -> !journal.log().activeIds().contains(quest.id()));
        // Quests that can be handed in come first: they are the next thing to do.
        quests.sort(Comparator.comparing(quest -> journal.log().status(quest) != Status.READY));
        return quests;
    }

    public boolean accept(Player player, Quest quest) {
        Journal journal = of(player);
        if (journal == null || !journal.log().accept(quest)) {
            return false;
        }
        journal.changed();
        countItems(player, journal);
        messages.send(player, "quest.accepted", name(player, quest));
        player.playSound(player, Sound.ITEM_BOOK_PAGE_TURN, 1, 1);
        return true;
    }

    public void abandon(Player player, Quest quest) {
        Journal journal = of(player);
        if (journal != null && journal.log().abandon(quest)) {
            journal.changed();
            messages.send(player, "quest.abandoned", name(player, quest));
        }
    }

    /** Counts a kill, a visit or a talk for every active quest. */
    public void count(Player player, Objective.Type type, Set<String> names) {
        Journal journal = of(player);
        if (journal == null) {
            return;
        }
        for (Quest quest : active(journal)) {
            if (journal.log().count(quest, type, names)) {
                journal.changed();
                announce(player, journal, quest);
            }
        }
    }

    /** Compares collect objectives with the inventory. Counting pick-ups would reward dropping the same item twice. */
    public void countItems(Player player, Journal journal) {
        for (Quest quest : active(journal)) {
            boolean wasReady = journal.log().status(quest) == Status.READY;
            boolean changed = false;
            for (int i = 0; i < quest.objectives().size(); i++) {
                Objective objective = quest.objectives().get(i);
                if (objective.type() == Objective.Type.COLLECT) {
                    changed |= journal.log().set(quest, i, held(player, Material.matchMaterial(objective.target())));
                }
            }
            if (changed) {
                journal.changed();
                if (!wasReady) {
                    announce(player, journal, quest);
                }
            }
        }
    }

    private void announce(Player player, Journal journal, Quest quest) {
        if (journal.log().status(quest) == Status.READY) {
            messages.send(player, "quest.ready", name(player, quest),
                    Messages.value("npc", messages.get(player, "npc." + quest.giver() + ".name")));
            player.playSound(player, Sound.BLOCK_NOTE_BLOCK_CHIME, 1, 1.4f);
        } else {
            player.playSound(player, Sound.ENTITY_EXPERIENCE_ORB_PICKUP, 0.4f, 1.3f);
        }
    }

    /** Takes the items, finishes the quest and pays. Safe to call twice: the second call does nothing. */
    public boolean handIn(Player player, Quest quest) {
        Journal journal = of(player);
        if (journal == null) {
            return false;
        }
        countItems(player, journal);
        if (!journal.log().finish(quest)) {
            return false;
        }
        for (Objective objective : quest.objectives()) {
            if (objective.type() == Objective.Type.COLLECT) {
                player.getInventory().removeItem(ItemStack.of(Material.matchMaterial(objective.target()), objective.amount()));
            }
        }
        journal.changed();
        reward(player, quest.petals(), quest.experience(), quest.id());
        player.showTitle(Title.title(messages.get(player, "quest.finished"), messages.get(player, "quest." + quest.id() + ".name")));
        player.playSound(player, Sound.UI_TOAST_CHALLENGE_COMPLETE, 0.6f, 1.2f);
        player.getWorld().spawnParticle(Particle.CHERRY_LEAVES, player.getLocation().add(0, 2.4, 0), 60, 0.8, 0.4, 0.8, 0);
        new QuestFinishEvent(player, quest.id()).callEvent();
        return true;
    }

    /** Pays petals, plus experience when SeasonBlades is installed. */
    public void reward(Player player, int petals, int experience, String reason) {
        Journal journal = of(player);
        if (journal == null) {
            return;
        }
        journal.addPetals(petals);
        blades.addExperience(player, experience, reason);
        player.sendMessage(rewardLine(player, petals, experience));
    }

    public Component rewardLine(Player viewer, int petals, int experience) {
        String key = blades.isPresent() && experience > 0 ? "reward.petals-and-experience" : "reward.petals";
        return messages.get(viewer, key, Messages.value("petals", petals), Messages.value("experience", experience));
    }

    /** Only plain items count, so a renamed keepsake is never taken. {@code removeItem} uses the same rule. */
    private static int held(Player player, Material material) {
        ItemStack plain = ItemStack.of(material);
        int count = 0;
        for (ItemStack item : player.getInventory().getStorageContents()) {
            if (item != null && item.isSimilar(plain)) {
                count += item.getAmount();
            }
        }
        return count;
    }

    private TagResolver name(Player player, Quest quest) {
        return Messages.value("quest", messages.get(player, "quest." + quest.id() + ".name"));
    }
}
