package io.github.salyys1.seasons.seasonquests.player;

import io.github.salyys1.seasons.common.storage.PlayerSessions;
import io.github.salyys1.seasons.common.text.MessageManager;
import io.github.salyys1.seasons.seasonquests.BladesBridge;
import io.github.salyys1.seasons.seasonquests.api.QuestFinishEvent;
import io.github.salyys1.seasons.seasonquests.quest.Quest;
import io.github.salyys1.seasons.seasonquests.quest.QuestBook;
import io.github.salyys1.seasons.seasonquests.quest.QuestLog.Status;
import io.github.salyys1.seasons.seasonquests.quest.QuestObjective;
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
public final class JournalManager {
    private final PlayerSessions<QuestJournal> sessions;
    private final QuestBook book;
    private final MessageManager messages;
    private final BladesBridge blades;
    private final ZoneId zone;

    public JournalManager(PlayerSessions<QuestJournal> sessions, QuestBook book, MessageManager messages, BladesBridge blades, ZoneId zone) {
        this.sessions = sessions;
        this.book = book;
        this.messages = messages;
        this.blades = blades;
        this.zone = zone;
    }

    /** The journal on today's date, or null while it is loading. */
    public QuestJournal getJournal(Player player) {
        QuestJournal journal = sessions.getSession(player);
        if (journal != null) {
            long today = LocalDate.now(zone).toEpochDay();
            if (journal.getLog().startDay(today, book.dailyOffer(today), book)) {
                journal.markChanged();
            }
        }
        return journal;
    }

    /** Active quests that still exist, in the order of the config file. */
    public List<Quest> getActive(QuestJournal journal) {
        List<Quest> quests = new ArrayList<>(book.getAll());
        quests.removeIf(quest -> !journal.getLog().getActiveIds().contains(quest.id()));
        // Quests that can be handed in come first: they are the next thing to do.
        quests.sort(Comparator.comparing(quest -> journal.getLog().getStatus(quest) != Status.READY));
        return quests;
    }

    public boolean accept(Player player, Quest quest) {
        QuestJournal journal = getJournal(player);
        if (journal == null || !journal.getLog().accept(quest)) {
            return false;
        }
        journal.markChanged();
        countItems(player, journal);
        messages.send(player, "quest.accepted", getQuestName(player, quest));
        player.playSound(player, Sound.ITEM_BOOK_PAGE_TURN, 1, 1);
        return true;
    }

    public void abandon(Player player, Quest quest) {
        QuestJournal journal = getJournal(player);
        if (journal != null && journal.getLog().abandon(quest)) {
            journal.markChanged();
            messages.send(player, "quest.abandoned", getQuestName(player, quest));
        }
    }

    /** Counts a kill, a visit or a talk for every active quest. */
    public void count(Player player, QuestObjective.Type type, Set<String> names) {
        QuestJournal journal = getJournal(player);
        if (journal == null) {
            return;
        }
        for (Quest quest : getActive(journal)) {
            if (journal.getLog().count(quest, type, names)) {
                journal.markChanged();
                announce(player, journal, quest);
            }
        }
    }

    /** Compares collect objectives with the inventory. Counting pick-ups would reward dropping the same item twice. */
    public void countItems(Player player, QuestJournal journal) {
        for (Quest quest : getActive(journal)) {
            boolean wasReady = journal.getLog().getStatus(quest) == Status.READY;
            boolean changed = false;
            for (int i = 0; i < quest.objectives().size(); i++) {
                QuestObjective objective = quest.objectives().get(i);
                if (objective.type() == QuestObjective.Type.COLLECT) {
                    changed |= journal.getLog().set(quest, i, countHeld(player, Material.matchMaterial(objective.target())));
                }
            }
            if (changed) {
                journal.markChanged();
                if (!wasReady) {
                    announce(player, journal, quest);
                }
            }
        }
    }

    private void announce(Player player, QuestJournal journal, Quest quest) {
        if (journal.getLog().getStatus(quest) == Status.READY) {
            messages.send(player, "quest.ready", getQuestName(player, quest),
                    MessageManager.asTag("npc", messages.get(player, "npc." + quest.giver() + ".name")));
            player.playSound(player, Sound.BLOCK_NOTE_BLOCK_CHIME, 1, 1.4f);
        } else {
            player.playSound(player, Sound.ENTITY_EXPERIENCE_ORB_PICKUP, 0.4f, 1.3f);
        }
    }

    /** Takes the items, finishes the quest and pays. Safe to call twice: the second call does nothing. */
    public boolean handIn(Player player, Quest quest) {
        QuestJournal journal = getJournal(player);
        if (journal == null) {
            return false;
        }
        countItems(player, journal);
        if (!journal.getLog().finish(quest)) {
            return false;
        }
        for (QuestObjective objective : quest.objectives()) {
            if (objective.type() == QuestObjective.Type.COLLECT) {
                player.getInventory().removeItem(ItemStack.of(Material.matchMaterial(objective.target()), objective.amount()));
            }
        }
        journal.markChanged();
        giveReward(player, quest.petals(), quest.experience(), quest.id());
        player.showTitle(Title.title(messages.get(player, "quest.finished"), messages.get(player, "quest." + quest.id() + ".name")));
        player.playSound(player, Sound.UI_TOAST_CHALLENGE_COMPLETE, 0.6f, 1.2f);
        player.getWorld().spawnParticle(Particle.CHERRY_LEAVES, player.getLocation().add(0, 2.4, 0), 60, 0.8, 0.4, 0.8, 0);
        new QuestFinishEvent(player, quest.id()).callEvent();
        return true;
    }

    /** Pays petals, plus experience when SeasonBlades is installed. */
    public void giveReward(Player player, int petals, int experience, String reason) {
        QuestJournal journal = getJournal(player);
        if (journal == null) {
            return;
        }
        journal.addPetals(petals);
        blades.addExperience(player, experience, reason);
        player.sendMessage(rewardLine(player, petals, experience));
    }

    public Component rewardLine(Player viewer, int petals, int experience) {
        String key = blades.isPresent() && experience > 0 ? "reward.petals-and-experience" : "reward.petals";
        return messages.get(viewer, key, MessageManager.asTag("petals", petals), MessageManager.asTag("experience", experience));
    }

    /** Only plain items count, so a renamed keepsake is never taken. {@code removeItem} uses the same rule. */
    private static int countHeld(Player player, Material material) {
        ItemStack plain = ItemStack.of(material);
        int count = 0;
        for (ItemStack item : player.getInventory().getStorageContents()) {
            if (item != null && item.isSimilar(plain)) {
                count += item.getAmount();
            }
        }
        return count;
    }

    private TagResolver getQuestName(Player player, Quest quest) {
        return MessageManager.asTag("quest", messages.get(player, "quest." + quest.id() + ".name"));
    }
}
