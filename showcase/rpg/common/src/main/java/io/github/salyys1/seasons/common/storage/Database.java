package io.github.salyys1.seasons.common.storage;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;

/**
 * One SQLite file, one connection and one thread.
 *
 * <p>The single thread is the design, not a shortcut: work runs in the order it was submitted, so a load after a quick
 * reconnect always sees the save from the quit before it. The driver is the one Paper already ships.
 */
public final class Database implements AutoCloseable {
    /** Work that runs inside one transaction. */
    @FunctionalInterface
    public interface Work<T> {
        T run(Connection connection) throws SQLException;
    }

    private final ExecutorService thread;
    private final Connection connection;

    private Database(ExecutorService thread, Connection connection) {
        this.thread = thread;
        this.connection = connection;
    }

    /**
     * Opens the file and applies missing migrations. Blocks, so call it once while the plugin enables.
     *
     * @param migrations SQL scripts in order. Append new ones; never edit one that was released.
     */
    public static Database open(Path file, String threadName, List<String> migrations) throws IOException, SQLException {
        Files.createDirectories(file.getParent());
        try {
            Class.forName("org.sqlite.JDBC");
        } catch (ClassNotFoundException missing) {
            throw new SQLException("This server does not ship the SQLite driver", missing);
        }
        Connection connection = DriverManager.getConnection("jdbc:sqlite:" + file.toAbsolutePath());
        try {
            try (Statement statement = connection.createStatement()) {
                statement.execute("PRAGMA journal_mode=WAL");
                statement.execute("PRAGMA synchronous=NORMAL");
                statement.execute("PRAGMA foreign_keys=ON");
            }
            migrate(connection, migrations);
        } catch (SQLException failure) {
            connection.close();
            throw failure;
        }
        ExecutorService thread = Executors.newSingleThreadExecutor(Thread.ofPlatform().name(threadName).factory());
        return new Database(thread, connection);
    }

    private static void migrate(Connection connection, List<String> migrations) throws SQLException {
        int version;
        try (Statement statement = connection.createStatement();
                ResultSet result = statement.executeQuery("PRAGMA user_version")) {
            version = result.getInt(1);
        }
        if (version > migrations.size()) {
            throw new SQLException("The database was written by a newer plugin version (schema " + version + ")");
        }
        for (int next = version; next < migrations.size(); next++) {
            String script = migrations.get(next);
            int newVersion = next + 1;
            transaction(connection, open -> {
                try (Statement statement = open.createStatement()) {
                    for (String sql : script.split(";")) {
                        if (!sql.isBlank()) {
                            statement.execute(sql);
                        }
                    }
                    statement.execute("PRAGMA user_version=" + newVersion);
                }
                return null;
            });
        }
    }

    /** Queues work on the database thread. The future completes there, so hop back before touching the game. */
    public <T> CompletableFuture<T> submit(Work<T> work) {
        CompletableFuture<T> future = new CompletableFuture<>();
        try {
            thread.execute(() -> {
                try {
                    future.complete(transaction(connection, work));
                } catch (Throwable failure) {
                    future.completeExceptionally(failure);
                }
            });
        } catch (RejectedExecutionException closed) {
            future.completeExceptionally(closed);
        }
        return future;
    }

    private static <T> T transaction(Connection connection, Work<T> work) throws SQLException {
        connection.setAutoCommit(false);
        try {
            T result = work.run(connection);
            connection.commit();
            return result;
        } catch (SQLException | RuntimeException failure) {
            connection.rollback();
            throw failure;
        } finally {
            connection.setAutoCommit(true);
        }
    }

    /** Finishes queued work, waits at most ten seconds for it, then closes the file. */
    @Override
    public void close() throws SQLException {
        thread.shutdown();
        try {
            if (!thread.awaitTermination(10, TimeUnit.SECONDS)) {
                thread.shutdownNow();
                throw new SQLException("Saving took longer than 10 seconds; the last changes may be lost");
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } finally {
            connection.close();
        }
    }
}
