package io.github.salyys1.seasons.seasonblades.progress;

import static org.junit.jupiter.api.Assertions.assertEquals;

import io.github.salyys1.seasons.common.Season;
import io.github.salyys1.seasons.common.storage.Database;
import java.nio.file.Path;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ProfileStoreTest {
    private static final UUID PLAYER = new UUID(1, 2);

    @TempDir
    Path folder;

    private Database open() throws Exception {
        return Database.open(folder.resolve("profiles.db"), "test", ProfileStore.MIGRATIONS);
    }

    @Test
    void anUnknownPlayerIsNew() throws Exception {
        try (Database database = open()) {
            assertEquals(PlayerProfile.NEW, new ProfileStore(database).load(PLAYER).join());
        }
    }

    @Test
    void survivesARestart() throws Exception {
        PlayerProfile saved = new PlayerProfile(Season.WINTER, new LevelCurve.Progress(7, 123), Map.of("keen_edge", 3, "deep_well", 1));
        try (Database database = open()) {
            ProfileStore store = new ProfileStore(database);
            store.save(PLAYER, saved.withSeason(Season.SPRING));
            store.save(PLAYER, saved);
        }
        try (Database database = open()) {
            assertEquals(saved, new ProfileStore(database).load(PLAYER).join());
        }
    }

    @Test
    void aQuickReconnectSeesTheSaveBeforeIt() throws Exception {
        try (Database database = open()) {
            ProfileStore store = new ProfileStore(database);
            for (int level = 1; level <= 50; level++) {
                store.save(PLAYER, PlayerProfile.NEW.withProgress(new LevelCurve.Progress(level, 0)));
                assertEquals(level, store.load(PLAYER).join().level());
            }
        }
    }
}
