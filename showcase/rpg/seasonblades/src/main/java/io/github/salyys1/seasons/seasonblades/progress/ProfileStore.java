package io.github.salyys1.seasons.seasonblades.progress;

import io.github.salyys1.seasons.common.Season;
import io.github.salyys1.seasons.common.storage.Database;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;

/** Reads and writes profiles. Every method returns at once; the work happens on the database thread. */
public final class ProfileStore {
    public static final List<String> MIGRATIONS = List.of("""
            CREATE TABLE profile (
                player TEXT PRIMARY KEY,
                season TEXT,
                level INTEGER NOT NULL,
                experience INTEGER NOT NULL
            );
            CREATE TABLE profile_node (
                player TEXT NOT NULL REFERENCES profile(player) ON DELETE CASCADE,
                node TEXT NOT NULL,
                rank INTEGER NOT NULL,
                PRIMARY KEY (player, node)
            )""");

    private final Database database;

    public ProfileStore(Database database) {
        this.database = database;
    }

    public CompletableFuture<PlayerProfile> load(UUID player) {
        return database.submit(connection -> {
            Map<String, Integer> ranks = new HashMap<>();
            try (PreparedStatement select = connection.prepareStatement(
                    "SELECT node, rank FROM profile_node WHERE player = ?")) {
                select.setString(1, player.toString());
                try (ResultSet row = select.executeQuery()) {
                    while (row.next()) {
                        ranks.put(row.getString("node"), row.getInt("rank"));
                    }
                }
            }
            try (PreparedStatement select = connection.prepareStatement(
                    "SELECT season, level, experience FROM profile WHERE player = ?")) {
                select.setString(1, player.toString());
                try (ResultSet row = select.executeQuery()) {
                    if (!row.next()) {
                        return PlayerProfile.NEW;
                    }
                    String season = row.getString("season");
                    return new PlayerProfile(season == null ? null : Season.valueOf(season),
                            new LevelCurve.Progress(row.getInt("level"), row.getInt("experience")), ranks);
                }
            }
        });
    }

    public CompletableFuture<Void> save(UUID player, PlayerProfile profile) {
        return database.submit(connection -> {
            try (PreparedStatement upsert = connection.prepareStatement("""
                    INSERT INTO profile (player, season, level, experience) VALUES (?, ?, ?, ?)
                    ON CONFLICT (player) DO UPDATE SET
                        season = excluded.season, level = excluded.level, experience = excluded.experience""")) {
                upsert.setString(1, player.toString());
                upsert.setString(2, profile.season() == null ? null : profile.season().name());
                upsert.setInt(3, profile.level());
                upsert.setInt(4, profile.progress().experience());
                upsert.executeUpdate();
            }
            saveRanks(connection, player, profile.ranks());
            return null;
        });
    }

    private static void saveRanks(Connection connection, UUID player, Map<String, Integer> ranks) throws SQLException {
        try (PreparedStatement upsert = connection.prepareStatement("""
                INSERT INTO profile_node (player, node, rank) VALUES (?, ?, ?)
                ON CONFLICT (player, node) DO UPDATE SET rank = excluded.rank""")) {
            for (Map.Entry<String, Integer> rank : ranks.entrySet()) {
                upsert.setString(1, player.toString());
                upsert.setString(2, rank.getKey());
                upsert.setInt(3, rank.getValue());
                upsert.addBatch();
            }
            upsert.executeBatch();
        }
    }
}
