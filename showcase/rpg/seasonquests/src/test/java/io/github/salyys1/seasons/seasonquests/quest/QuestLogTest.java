package io.github.salyys1.seasons.seasonquests.quest;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.github.salyys1.seasons.seasonquests.quest.QuestLog.Snapshot;
import io.github.salyys1.seasons.seasonquests.quest.QuestLog.Status;
import io.github.salyys1.seasons.seasonquests.quest.QuestObjective.Type;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

class QuestLogTest {
    private static final Quest FIRST = new Quest("first", "mira", false, "",
            List.of(new QuestObjective(Type.KILL, "zombie", 2), new QuestObjective(Type.COLLECT, "cod", 3)), 10, 0);
    private static final Quest SECOND = new Quest("second", "mira", false, "first",
            List.of(new QuestObjective(Type.TALK, "koa", 1)), 10, 0);
    private static final Quest DAILY = new Quest("daily", "koa", true, "",
            List.of(new QuestObjective(Type.KILL, "zombie", 1)), 5, 0);
    private static final QuestBook BOOK = new QuestBook(List.of(FIRST, SECOND, DAILY), 1);

    private final QuestLog log = new QuestLog(Snapshot.EMPTY);

    private void finishFirst() {
        log.accept(FIRST);
        log.count(FIRST, Type.KILL, Set.of("zombie"));
        log.count(FIRST, Type.KILL, Set.of("zombie"));
        log.set(FIRST, 1, 3);
        assertTrue(log.finish(FIRST));
    }

    @Test
    void goesThroughEveryStatus() {
        assertEquals(Status.AVAILABLE, log.getStatus(FIRST));
        assertTrue(log.accept(FIRST));
        assertEquals(Status.ACTIVE, log.getStatus(FIRST));
        assertTrue(log.count(FIRST, Type.KILL, Set.of("zombie", "petal_husk")));
        assertTrue(log.count(FIRST, Type.KILL, Set.of("zombie")));
        assertFalse(log.count(FIRST, Type.KILL, Set.of("zombie")), "already full");
        assertFalse(log.count(FIRST, Type.KILL, Set.of("cow")));
        assertEquals(Status.ACTIVE, log.getStatus(FIRST));
        assertTrue(log.set(FIRST, 1, 64));
        assertEquals(3, log.getProgress(FIRST, 1), "never more than needed");
        assertEquals(Status.READY, log.getStatus(FIRST));
        assertTrue(log.finish(FIRST));
        assertEquals(Status.FINISHED, log.getStatus(FIRST));
    }

    @Test
    void aRewardIsPaidOnce() {
        finishFirst();
        assertFalse(log.finish(FIRST));
        assertFalse(log.accept(FIRST));
    }

    @Test
    void droppingTheItemsTakesReadyBack() {
        log.accept(FIRST);
        log.set(FIRST, 0, 2);
        log.set(FIRST, 1, 3);
        assertEquals(Status.READY, log.getStatus(FIRST));
        log.set(FIRST, 1, 2);
        assertFalse(log.finish(FIRST));
    }

    @Test
    void nothingCountsBeforeTheQuestIsAccepted() {
        assertFalse(log.count(FIRST, Type.KILL, Set.of("zombie")));
        assertFalse(log.finish(FIRST));
        assertEquals(Status.AVAILABLE, log.getStatus(FIRST));
    }

    @Test
    void requirementsUnlockTheNextQuest() {
        assertEquals(Status.LOCKED, log.getStatus(SECOND));
        assertFalse(log.accept(SECOND));
        finishFirst();
        assertTrue(log.accept(SECOND));
    }

    @Test
    void abandoningLosesTheProgress() {
        log.accept(FIRST);
        log.count(FIRST, Type.KILL, Set.of("zombie"));
        assertTrue(log.abandon(FIRST));
        assertFalse(log.abandon(FIRST));
        log.accept(FIRST);
        assertEquals(0, log.getProgress(FIRST, 0));
    }

    @Test
    void dailyQuestsComeBackTheNextDay() {
        assertEquals(Status.LOCKED, log.getStatus(DAILY), "not offered yet");
        assertTrue(log.startDay(100, Set.of("daily"), BOOK));
        log.accept(DAILY);
        log.count(DAILY, Type.KILL, Set.of("zombie"));
        assertTrue(log.finish(DAILY));
        assertFalse(log.startDay(100, Set.of("daily"), BOOK));
        assertEquals(Status.FINISHED, log.getStatus(DAILY));
        assertTrue(log.startDay(101, Set.of("daily"), BOOK));
        assertEquals(Status.AVAILABLE, log.getStatus(DAILY));
    }

    @Test
    void anUnfinishedDailyQuestLeavesWithItsDay() {
        log.startDay(100, Set.of("daily"), BOOK);
        log.accept(DAILY);
        log.accept(FIRST);
        log.startDay(101, Set.of(), BOOK);
        assertEquals(Set.of("first"), log.getActiveIds());
    }

    @Test
    void aSnapshotRestoresEverything() {
        finishFirst();
        log.startDay(100, Set.of("daily"), BOOK);
        log.accept(SECOND);
        assertEquals(log.createSnapshot(), new QuestLog(log.createSnapshot()).createSnapshot());
    }

    @Test
    void survivesAnObjectiveThatWasAddedLater() {
        QuestLog old = new QuestLog(new Snapshot(Map.of("first", List.of(2)), Set.of(), 0, Set.of()));
        assertEquals(Status.ACTIVE, old.getStatus(FIRST));
        assertTrue(old.set(FIRST, 1, 3));
        assertEquals(Status.READY, old.getStatus(FIRST));
    }
}
