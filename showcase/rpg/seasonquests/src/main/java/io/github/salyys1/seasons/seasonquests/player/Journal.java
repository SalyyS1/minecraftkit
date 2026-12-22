package io.github.salyys1.seasons.seasonquests.player;

import io.github.salyys1.seasons.common.storage.PlayerSessions;
import io.github.salyys1.seasons.seasonquests.quest.QuestLog;

/** The quest log and the petals of one online player. Both are saved together, so a reward can never be paid twice. */
public final class Journal extends PlayerSessions.Session {
    /** Everything that is written to the database. */
    public record Data(int petals, QuestLog.Snapshot log) {
        public static final Data NEW = new Data(0, QuestLog.Snapshot.EMPTY);
    }

    private final QuestLog log;
    private int petals;
    private boolean tracked = true;

    public Journal(Data data) {
        petals = data.petals();
        log = new QuestLog(data.log());
    }

    public Data data() {
        return new Data(petals, log.snapshot());
    }

    public QuestLog log() {
        return log;
    }

    /** Call after every change of the quest log. */
    public void changed() {
        markDirty();
    }

    public int petals() {
        return petals;
    }

    public void addPetals(int amount) {
        petals = Math.addExact(petals, amount);
        markDirty();
    }

    public boolean tracked() {
        return tracked;
    }

    public void toggleTracked() {
        tracked = !tracked;
    }
}
