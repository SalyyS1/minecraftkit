package io.github.salyys1.seasons.seasonquests.player;

import io.github.salyys1.seasons.common.storage.Database;
import io.github.salyys1.seasons.seasonquests.quest.QuestLog;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.stream.Collectors;

/** Reads and writes journals. Each save is one transaction: progress and petals change together or not at all. */
public final class JournalStore {
    public static final List<String> MIGRATIONS = List.of("""
            CREATE TABLE journal (
                player TEXT PRIMARY KEY,
                petals INTEGER NOT NULL,
                day INTEGER NOT NULL
            );
            CREATE TABLE active_quest (
                player TEXT NOT NULL,
                quest TEXT NOT NULL,
                progress TEXT NOT NULL,
                PRIMARY KEY (player, quest)
            );
            CREATE TABLE finished_quest (
                player TEXT NOT NULL,
                quest TEXT NOT NULL,
                daily INTEGER NOT NULL,
                PRIMARY KEY (player, quest, daily)
            )""");

    private final Database database;

    public JournalStore(Database database) {
        this.database = database;
    }

    public CompletableFuture<QuestJournal.Data> load(UUID player) {
        String id = player.toString();
        return database.submit(connection -> {
            int petals;
            long day;
            try (PreparedStatement select = select(connection, "SELECT petals, day FROM journal WHERE player = ?", id);
                    ResultSet row = select.executeQuery()) {
                if (!row.next()) {
                    return QuestJournal.Data.NEW;
                }
                petals = row.getInt("petals");
                day = row.getLong("day");
            }
            Map<String, List<Integer>> active = new HashMap<>();
            try (PreparedStatement select =
                            select(connection, "SELECT quest, progress FROM active_quest WHERE player = ?", id);
                    ResultSet row = select.executeQuery()) {
                while (row.next()) {
                    active.put(row.getString("quest"),
                            Arrays.stream(row.getString("progress").split(",")).map(Integer::valueOf).toList());
                }
            }
            Set<String> finished = new HashSet<>();
            Set<String> finishedToday = new HashSet<>();
            try (PreparedStatement select =
                            select(connection, "SELECT quest, daily FROM finished_quest WHERE player = ?", id);
                    ResultSet row = select.executeQuery()) {
                while (row.next()) {
                    (row.getBoolean("daily") ? finishedToday : finished).add(row.getString("quest"));
                }
            }
            return new QuestJournal.Data(petals, new QuestLog.Snapshot(active, finished, day, finishedToday));
        });
    }

    private static PreparedStatement select(Connection connection, String sql, String player) throws SQLException {
        PreparedStatement statement = connection.prepareStatement(sql);
        statement.setString(1, player);
        return statement;
    }

    public CompletableFuture<Void> save(UUID player, QuestJournal.Data data) {
        String id = player.toString();
        return database.submit(connection -> {
            update(connection, "INSERT OR REPLACE INTO journal (player, petals, day) VALUES (?, ?, ?)",
                    id, data.petals(), data.log().day());
            update(connection, "DELETE FROM active_quest WHERE player = ?", id);
            for (Map.Entry<String, List<Integer>> quest : data.log().active().entrySet()) {
                String progress = quest.getValue().stream().map(String::valueOf).collect(Collectors.joining(","));
                update(connection, "INSERT INTO active_quest (player, quest, progress) VALUES (?, ?, ?)",
                        id, quest.getKey(), progress);
            }
            update(connection, "DELETE FROM finished_quest WHERE player = ?", id);
            insertFinished(connection, id, data.log().finished(), false);
            insertFinished(connection, id, data.log().finishedToday(), true);
            return null;
        });
    }

    private static void insertFinished(Connection connection, String player, Set<String> quests, boolean daily)
            throws SQLException {
        for (String quest : quests) {
            update(connection, "INSERT INTO finished_quest (player, quest, daily) VALUES (?, ?, ?)", player, quest, daily);
        }
    }

    private static void update(Connection connection, String sql, Object... values) throws SQLException {
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            for (int i = 0; i < values.length; i++) {
                statement.setObject(i + 1, values[i]);
            }
            statement.executeUpdate();
        }
    }
}
