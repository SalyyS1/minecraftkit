package io.github.salyys1.seasons.common.storage;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Path;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;
import java.util.concurrent.CompletionException;
import java.util.concurrent.RejectedExecutionException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class DatabaseTest {
    private static final String FIRST = "CREATE TABLE coin (amount INTEGER NOT NULL)";

    @TempDir
    Path folder;

    private Database open(String... migrations) throws Exception {
        return Database.open(folder.resolve("data").resolve("test.db"), "test-database", List.of(migrations));
    }

    private static Void execute(Connection connection, String sql) throws SQLException {
        try (Statement statement = connection.createStatement()) {
            statement.execute(sql);
        }
        return null;
    }

    private static int sum(Connection connection) throws SQLException {
        try (Statement statement = connection.createStatement();
                ResultSet result = statement.executeQuery("SELECT COALESCE(SUM(amount), 0) FROM coin")) {
            return result.getInt(1);
        }
    }

    @Test
    void closeWaitsForQueuedWork() throws Exception {
        try (Database database = open(FIRST)) {
            for (int i = 0; i < 200; i++) {
                database.submit(connection -> execute(connection, "INSERT INTO coin VALUES (1)"));
            }
        }
        try (Database database = open(FIRST)) {
            assertEquals(200, database.submit(DatabaseTest::sum).join());
        }
    }

    @Test
    void aFailureUndoesTheWholeTransaction() throws Exception {
        try (Database database = open(FIRST)) {
            var failed = database.submit(connection -> {
                execute(connection, "INSERT INTO coin VALUES (5)");
                return execute(connection, "INSERT INTO missing_table VALUES (1)");
            });
            assertInstanceOf(SQLException.class, assertThrows(CompletionException.class, failed::join).getCause());
            assertEquals(0, database.submit(DatabaseTest::sum).join());
        }
    }

    @Test
    void newMigrationsRunOnceAndKeepTheData() throws Exception {
        try (Database database = open(FIRST)) {
            database.submit(connection -> execute(connection, "INSERT INTO coin VALUES (7)")).join();
        }
        String second = "ALTER TABLE coin ADD COLUMN note TEXT";
        for (int start = 0; start < 2; start++) {
            try (Database database = open(FIRST, second)) {
                assertEquals(7, database.submit(DatabaseTest::sum).join());
            }
        }
    }

    @Test
    void refusesADatabaseFromANewerPlugin() throws Exception {
        open(FIRST, "CREATE TABLE other (id INTEGER)").close();
        assertTrue(assertThrows(SQLException.class, () -> open(FIRST)).getMessage().contains("newer"));
    }

    @Test
    void workAfterCloseFailsInsteadOfDisappearing() throws Exception {
        Database database = open(FIRST);
        database.close();
        var late = database.submit(DatabaseTest::sum);
        assertInstanceOf(RejectedExecutionException.class, assertThrows(CompletionException.class, late::join).getCause());
    }
}
