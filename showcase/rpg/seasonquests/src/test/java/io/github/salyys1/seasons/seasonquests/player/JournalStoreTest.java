package io.github.salyys1.seasons.seasonquests.player;

import static org.junit.jupiter.api.Assertions.assertEquals;

import io.github.salyys1.seasons.common.storage.Database;
import io.github.salyys1.seasons.seasonquests.quest.QuestLog.Snapshot;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class JournalStoreTest {
    private static final UUID PLAYER = new UUID(3, 4);

    @TempDir
    Path folder;

    private Database open() throws Exception {
        return Database.open(folder.resolve("journals.db"), "test", JournalStore.MIGRATIONS);
    }

    @Test
    void anUnknownPlayerIsNew() throws Exception {
        try (Database database = open()) {
            assertEquals(QuestJournal.Data.NEW, new JournalStore(database).load(PLAYER).join());
        }
    }

    @Test
    void theLastSaveReplacesTheOneBefore() throws Exception {
        QuestJournal.Data first = new QuestJournal.Data(10, new Snapshot(
                Map.of("a", List.of(1, 0), "b", List.of(2)), Set.of(), 100, Set.of("daily")));
        QuestJournal.Data second = new QuestJournal.Data(40, new Snapshot(
                Map.of("b", List.of(3)), Set.of("a"), 101, Set.of()));
        try (Database database = open()) {
            JournalStore store = new JournalStore(database);
            store.save(PLAYER, first);
            assertEquals(first, store.load(PLAYER).join());
            store.save(PLAYER, second);
            store.save(new UUID(9, 9), first);
        }
        try (Database database = open()) {
            assertEquals(second, new JournalStore(database).load(PLAYER).join());
        }
    }
}
