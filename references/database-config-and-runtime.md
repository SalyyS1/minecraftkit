# Database, Configuration, And Runtime

Settings files, player data and the threads between them. Load
[Plugin build and shipping](plugin-build-and-shipping.md) first. Working code: `showcase/rpg/common`
(`ConfigReader`, `PluginFiles`, `Database`, `PlayerSessions`) with tests.

## Contents

- [Which storage](#which-storage)
- [Configuration](#configuration)
- [SQLite in one class](#sqlite-in-one-class)
- [MySQL, MariaDB, PostgreSQL](#mysql-mariadb-postgresql)
- [Player data: load, change, save](#player-data-load-change-save)
- [Migrations and backups](#migrations-and-backups)
- [Shutdown](#shutdown)
- [Security](#security)
- [Pitfalls](#pitfalls)
- [Tests](#tests)

## Which Storage

| Data | Use | Reason |
|---|---|---|
| Settings that an owner edits | YAML | comments; everybody knows it |
| Positions or toggles the plugin writes itself | a separate YAML or JSON file | rewriting never destroys the owner's comments |
| Player data, one server | SQLite | Paper ships the driver; transactions; one file to back up |
| Player data, several servers | MySQL, MariaDB or PostgreSQL | several writers |
| A few values on an item or entity | `PersistentDataContainer` | moves with the object |

Never put a database file, password or real player data into the jar or the repository.

## Configuration

Read files into one immutable object and check everything at that moment. Game code sees only that object.

- Collect **all** problems, then fail once: `classes.yml: classes.winter.skills.frost_lance.mana needs a number`.
- Check ranges and references too: a quest that names an unknown NPC, a skill id without code, two equal combos.
- Load with `YamlConfiguration.load(...)`. It throws on a broken file. `JavaPlugin.reloadConfig()` only logs and
  continues with defaults.
- Never rewrite the owner's file to add a missing key. For language files, start from the texts in the jar and put the
  owner's texts on top, so new texts of an update appear by themselves.
- Reload: read and check first, replace after. On a mistake the old object stays.
- YAML traps: `no`, `on` and `off` become booleans; `#D9662B` without quotes is a comment; `1.10` is the number 1.1.

Write files that the plugin owns in one step, off the main thread. After a crash the old or the new file is there,
never half of one:

```java
Path temporary = file.resolveSibling(file.getFileName() + ".tmp");
Files.writeString(temporary, content);
Files.move(temporary, file, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
```

The temporary file must be in the same folder. An atomic move between two disks fails.

## SQLite In One Class

One file, one connection, one thread. SQLite has a single writer anyway, and a queue gives something more valuable than
speed: a load after a quick reconnect always sees the save from the quit before it.

```java
Class.forName("org.sqlite.JDBC");                       // Paper has the driver, nothing to shade
connection = DriverManager.getConnection("jdbc:sqlite:" + file.toAbsolutePath());
// PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA foreign_keys=ON
thread = Executors.newSingleThreadExecutor();

public <T> CompletableFuture<T> submit(Work<T> work) {
    CompletableFuture<T> future = new CompletableFuture<>();
    try {
        thread.execute(() -> {
            try { future.complete(transaction(connection, work)); }
            catch (Throwable failure) { future.completeExceptionally(failure); }
        });
    } catch (RejectedExecutionException closed) { future.completeExceptionally(closed); }
    return future;
}
```

Each unit of work is one transaction: commit at the end, roll back on any exception. Use the same driver version in
tests as the server (`testRuntimeOnly("org.xerial:sqlite-jdbc:3.49.1.0")` for Paper 1.21.11).

## MySQL, MariaDB, PostgreSQL

- Use a pool. HikariCP (7.1.0 in December 2026) is the usual one and is not part of Paper: shade and relocate it, or
  load it as a library.
- Paper 1.21.11 ships MySQL Connector/J 9.2.0. It has no PostgreSQL driver.
- Start with `maximumPoolSize` 4 to 8. More connections than the database can serve make everything slower.
- Set `connectionTimeout`, a socket timeout, and a limit for waiting work. A dead database must end in an error message,
  not in a growing queue.
- Two servers may hold the same player for a moment during a switch. Use a version column or a lock row, and let the new
  server wait until the old one has saved.
- Retry only network errors, a few times, with a pause. A wrong password does not get better.

## Player Data: Load, Change, Save

```text
join   -> load on the database thread -> back through player.getScheduler() -> keep in memory
play   -> change memory only, mark dirty
timer  -> save dirty players (every 60 s)
quit   -> save if dirty, forget
stop   -> save dirty players, wait up to 10 s, close
```

Rules that prevent lost progress:

1. **Loading failed is not "new player".** Without data the feature is off and nothing is saved.
2. The load comes back after the player left: `entity.getScheduler()` drops the task by itself. Check
   `player.isConnected()` as well.
3. Give the saver an immutable copy. The game changes the original while the thread writes.
4. A failed save marks the player dirty again.
5. Things that belong together go into one transaction: "quest finished" and "petals paid" in the same save. After a
   crash the player has both or neither.

## Migrations And Backups

SQLite has a free version number in the file:

```java
int version = query("PRAGMA user_version");
for (int next = version; next < MIGRATIONS.size(); next++)
    transaction: run MIGRATIONS.get(next), then "PRAGMA user_version=" + (next + 1)
```

- Only append to the list. Never edit a script that was released.
- Refuse to start when the file is newer than the plugin. An old plugin would damage it.
- On MySQL most `ALTER TABLE` statements commit at once and cannot be rolled back. Make each step safe to run again.
- Before a step that deletes or rewrites data, make a copy: `VACUUM INTO 'backup.db'` works on an open SQLite file.
  Copying the `.db` file alone misses what is still in the `-wal` file.
- A backup counts after you have restored it once.

## Shutdown

`onDisable` runs on the main thread and the server waits for it.

1. Cancel timers and unregister listeners, so nothing new starts.
2. Queue the last saves.
3. `thread.shutdown()`, then `awaitTermination(10, SECONDS)`. Log an error when it is not enough.
4. Close the connection or pool.

The entity, region and async schedulers do not run your tasks after the plugin is disabled. A save that is started there
is lost; use your own thread and wait for it.

## Security

- `PreparedStatement` for every value. A table or column name from a config needs a fixed list of allowed names.
- The database user may change its own schema and nothing else.
- Never log a JDBC URL with a password, not in an exception either.
- Player names in a MiniMessage text go through `Placeholder.unparsed`. Otherwise a name or an anvil text can carry tags.
- Build file names from UUIDs, never from player input.

## Pitfalls

| Symptom | Cause |
|---|---|
| Lag spike on join | SQL on the main thread |
| Progress lost after a fast reconnect | load and save ran on different threads |
| Quest reward paid twice after a crash | reward and quest state saved separately |
| `SQLITE_BUSY` | a second connection to the same file |
| Server hangs on stop | waiting without a time limit |
| `IllegalStateException: async` | Bukkit call inside `thenAccept`; go through the entity scheduler |

## Tests

With a temporary folder and the real driver, no server is needed:

- 200 queued writes, close, open again: all 200 are there;
- an exception in the second statement removes the first one;
- each migration runs once and keeps the data; a newer file is refused;
- save and load in a loop always returns the last save;
- the config files inside the jar are valid, and two broken values give two messages;
- all language files have the same keys.

Sources: [Paper: using databases](https://docs.papermc.io/paper/dev/using-databases/),
[Paper: configuration](https://docs.papermc.io/paper/dev/plugin-configurations/),
[SQLite WAL](https://www.sqlite.org/wal.html), [HikariCP](https://github.com/brettwooldridge/HikariCP).
