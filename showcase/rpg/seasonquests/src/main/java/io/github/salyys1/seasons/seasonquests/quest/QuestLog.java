package io.github.salyys1.seasons.seasonquests.quest;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * The quest state of one player and every rule that changes it. It knows nothing about Bukkit, so all rules are unit
 * tested. Days are epoch days in the time zone of the config.
 */
public final class QuestLog {
    public enum Status {
        /** The quest before this one is not finished, or a daily quest is not on today's list. */
        LOCKED,
        AVAILABLE,
        ACTIVE,
        /** Every objective is done; the giver is waiting. */
        READY,
        FINISHED
    }

    /** Immutable copy for the database. */
    public record Snapshot(Map<String, List<Integer>> active, Set<String> finished, long day, Set<String> finishedToday) {
        public static final Snapshot EMPTY = new Snapshot(Map.of(), Set.of(), 0, Set.of());
    }

    private final Map<String, List<Integer>> active = new HashMap<>();
    private final Set<String> finished;
    private final Set<String> finishedToday;
    private long day;
    private Set<String> dailyOffer = Set.of();

    public QuestLog(Snapshot saved) {
        saved.active().forEach((id, progress) -> active.put(id, new ArrayList<>(progress)));
        finished = new HashSet<>(saved.finished());
        finishedToday = new HashSet<>(saved.finishedToday());
        day = saved.day();
    }

    public Snapshot createSnapshot() {
        Map<String, List<Integer>> copy = new HashMap<>();
        active.forEach((id, progress) -> copy.put(id, List.copyOf(progress)));
        return new Snapshot(Map.copyOf(copy), Set.copyOf(finished), day, Set.copyOf(finishedToday));
    }

    /**
     * Moves the log to a day. A daily quest from yesterday that is still in progress may be finished as long as it is
     * on the new list; otherwise it disappears.
     *
     * @return true if it is a new day for this player
     */
    public boolean startDay(long today, Set<String> offer, QuestBook book) {
        dailyOffer = Set.copyOf(offer);
        if (day == today) {
            return false;
        }
        day = today;
        finishedToday.clear();
        active.keySet().removeIf(id -> book.get(id) != null && book.get(id).daily() && !offer.contains(id));
        return true;
    }

    public Status getStatus(Quest quest) {
        if (quest.daily() ? finishedToday.contains(quest.id()) : finished.contains(quest.id())) {
            return Status.FINISHED;
        }
        if (active.containsKey(quest.id())) {
            return isDone(quest) ? Status.READY : Status.ACTIVE;
        }
        boolean unlocked = quest.requires().isEmpty() || finished.contains(quest.requires());
        return unlocked && (!quest.daily() || dailyOffer.contains(quest.id())) ? Status.AVAILABLE : Status.LOCKED;
    }

    public boolean accept(Quest quest) {
        if (getStatus(quest) != Status.AVAILABLE) {
            return false;
        }
        active.put(quest.id(), new ArrayList<>(quest.objectives().stream().map(objective -> 0).toList()));
        return true;
    }

    public boolean abandon(Quest quest) {
        return active.remove(quest.id()) != null;
    }

    /** Finishes a ready quest. Returns true exactly once per quest, or once per day for a daily quest. */
    public boolean finish(Quest quest) {
        if (getStatus(quest) != Status.READY) {
            return false;
        }
        active.remove(quest.id());
        (quest.daily() ? finishedToday : finished).add(quest.id());
        return true;
    }

    /**
     * Counts something the player did.
     *
     * @param names everything the target is called, for example the custom mob id and the entity type
     * @return true if the quest moved forward
     */
    public boolean count(Quest quest, QuestObjective.Type type, Set<String> names) {
        boolean changed = false;
        for (int i = 0; i < quest.objectives().size(); i++) {
            QuestObjective objective = quest.objectives().get(i);
            if (objective.matches(type, names)) {
                changed |= set(quest, i, getProgress(quest, i) + 1);
            }
        }
        return changed;
    }

    /** Sets an objective to an absolute number, for items the player holds right now. It may also go down. */
    public boolean set(Quest quest, int index, int amount) {
        List<Integer> progress = active.get(quest.id());
        if (progress == null) {
            return false;
        }
        int capped = Math.min(amount, quest.objectives().get(index).amount());
        // The config may have gained an objective since the quest was accepted.
        while (progress.size() <= index) {
            progress.add(0);
        }
        return progress.set(index, capped) != capped;
    }

    public int getProgress(Quest quest, int index) {
        List<Integer> progress = active.getOrDefault(quest.id(), List.of());
        return index < progress.size() ? progress.get(index) : 0;
    }

    private boolean isDone(Quest quest) {
        for (int i = 0; i < quest.objectives().size(); i++) {
            if (getProgress(quest, i) < quest.objectives().get(i).amount()) {
                return false;
            }
        }
        return true;
    }

    /** Ids in no fixed order. May contain quests that were removed from the config. */
    public Set<String> getActiveIds() {
        return Set.copyOf(active.keySet());
    }
}
