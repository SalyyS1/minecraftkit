package io.github.salyys1.seasons.seasonquests;

import io.github.salyys1.seasons.common.config.PluginFiles;
import io.github.salyys1.seasons.common.fx.Stage;
import io.github.salyys1.seasons.common.fx.Telegraphs;
import io.github.salyys1.seasons.common.mob.Mobs;
import io.github.salyys1.seasons.common.storage.Database;
import io.github.salyys1.seasons.common.storage.PlayerSessions;
import io.github.salyys1.seasons.common.storage.SessionListener;
import io.github.salyys1.seasons.common.task.Tasks;
import io.github.salyys1.seasons.common.text.Dialogs;
import io.github.salyys1.seasons.common.text.Messages;
import io.github.salyys1.seasons.seasonquests.arena.WitheringEvent;
import io.github.salyys1.seasons.seasonquests.player.Journal;
import io.github.salyys1.seasons.seasonquests.player.JournalStore;
import io.github.salyys1.seasons.seasonquests.player.Journals;
import io.github.salyys1.seasons.seasonquests.quest.Objective;
import io.github.salyys1.seasons.seasonquests.quest.Quest;
import io.github.salyys1.seasons.seasonquests.ui.QuestDialogs;
import io.github.salyys1.seasons.seasonquests.ui.Tracker;
import io.github.salyys1.seasons.seasonquests.world.Npcs;
import io.github.salyys1.seasons.seasonquests.world.Places;
import io.papermc.paper.plugin.lifecycle.event.types.LifecycleEvents;
import io.papermc.paper.threadedregions.scheduler.ScheduledTask;
import java.io.IOException;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.logging.Level;
import org.bukkit.Location;
import org.bukkit.configuration.InvalidConfigurationException;
import org.bukkit.entity.Player;
import org.bukkit.event.HandlerList;
import org.bukkit.event.Listener;
import org.bukkit.plugin.java.JavaPlugin;

/**
 * Entry point, built like SeasonBlades: the database lives as long as the plugin, and everything that depends on the
 * config is one {@link Game} that a reload replaces as a whole.
 */
public final class SeasonQuests extends JavaPlugin {
    private static final int PLAYER_PERIOD = 10;

    record Game(
            QuestsConfig config, Messages messages, PlayerSessions<Journal> sessions, Journals journals,
            QuestDialogs dialogs, Tracker tracker, Places places, Npcs npcs, WitheringEvent withering, Mobs mobs,
            Stage stage, List<ScheduledTask> timers) {
    }

    private Tasks tasks;
    private Database database;
    private Game game;

    @Override
    public void onEnable() {
        tasks = new Tasks(this);
        try {
            database = Database.open(getDataPath().resolve("journals.db"), "SeasonQuests-database", JournalStore.MIGRATIONS);
            start(readFiles());
        } catch (IOException | SQLException | InvalidConfigurationException failure) {
            getLogger().log(Level.SEVERE, "SeasonQuests cannot start:\n" + failure.getMessage(), failure);
            getServer().getPluginManager().disablePlugin(this);
            return;
        }
        QuestsCommand command = new QuestsCommand(this);
        getLifecycleManager().registerEventHandler(LifecycleEvents.COMMANDS, event -> {
            event.registrar().register(command.quests(), "Quest log, daily quests and petals", List.of("quest"));
            event.registrar().register(command.withering(), "The Withering arena event");
        });
    }

    @Override
    public void onDisable() {
        if (game != null) {
            stop();
        }
        if (database != null) {
            try {
                database.close();
            } catch (SQLException failure) {
                getLogger().log(Level.SEVERE, "Could not close the database cleanly", failure);
            }
        }
    }

    Game game() {
        return game;
    }

    /** Applies the config files again. Returns null on success, or the problems while the old settings stay active. */
    String reload() {
        Loaded loaded;
        try {
            loaded = readFiles();
        } catch (IOException | InvalidConfigurationException invalid) {
            return invalid.getMessage();
        }
        stop();
        start(loaded);
        return null;
    }

    private record Loaded(QuestsConfig config, Messages messages, Places places) {
    }

    private Loaded readFiles() throws IOException, InvalidConfigurationException {
        PluginFiles files = new PluginFiles(this);
        QuestsConfig config = QuestsConfig.read(
                files.load("config.yml"), files.load("npcs.yml"), files.load("quests.yml"), files.load("arena.yml"));
        Places places = Places.load(getDataPath().resolve("places.yml"), getServer(), tasks, getLogger());
        return new Loaded(config, Messages.load(files, config.language()), places);
    }

    private void start(Loaded loaded) {
        QuestsConfig config = loaded.config();
        Messages messages = loaded.messages();
        Places places = loaded.places();
        Stage stage = new Stage(tasks);
        Telegraphs telegraphs = new Telegraphs(stage);
        Mobs mobs = new Mobs(tasks, telegraphs);
        JournalStore store = new JournalStore(database);
        PlayerSessions<Journal> sessions = new PlayerSessions<>(
                id -> store.load(id).thenApply(Journal::new),
                (id, journal) -> store.save(id, journal.data()),
                player -> messages.send(player, "journal.failed"), tasks, getLogger());
        Journals journals = new Journals(sessions, config.book(), messages, BladesBridge.find(getServer()), config.zone());
        QuestDialogs dialogs = new QuestDialogs(config.book(), journals, messages, new Dialogs(tasks), config.npcs());
        Tracker tracker = new Tracker(getServer(), journals, messages);
        Npcs npcs = new Npcs(this, tasks, config.npcs(), places, config.book(), journals, messages);
        WitheringEvent withering = new WitheringEvent(config.arena(), journals, messages, tasks, stage, telegraphs, mobs);

        for (Listener listener : List.of(
                new SessionListener(sessions), new QuestListener(journals, dialogs, tracker), mobs, withering)) {
            getServer().getPluginManager().registerEvents(listener, this);
        }
        List<ScheduledTask> timers = new ArrayList<>();
        timers.add(tasks.global(Npcs.PERIOD_TICKS, npcs::tick));
        timers.add(tasks.global(config.autosaveTicks(), sessions::saveAll));
        timers.add(tasks.global(PLAYER_PERIOD, () -> getServer().getOnlinePlayers().forEach(player ->
                tasks.run(player, () -> updatePlayer(player)))));
        if (config.arena().autoStartMinutes() > 0) {
            timers.add(tasks.global(config.arena().autoStartMinutes() * 60L * 20L, this::autoStart));
        }
        getServer().getOnlinePlayers().forEach(sessions::load);
        game = new Game(config, messages, sessions, journals, dialogs, tracker, places, npcs, withering, mobs, stage, timers);
    }

    private void stop() {
        game.timers().forEach(ScheduledTask::cancel);
        HandlerList.unregisterAll(this);
        game.withering().stop();
        game.npcs().clear();
        game.mobs().clear();
        game.stage().clear();
        game.tracker().clear();
        game.sessions().saveAll();
        game = null;
    }

    private void updatePlayer(Player player) {
        Journal journal = game == null ? null : game.journals().of(player);
        if (journal == null) {
            return;
        }
        game.journals().countItems(player, journal);
        visitPlaces(player, journal);
        game.tracker().update(player);
    }

    private void visitPlaces(Player player, Journal journal) {
        double radius = game.config().placeRadius();
        for (Quest quest : game.journals().active(journal)) {
            for (Objective objective : quest.objectives()) {
                if (objective.type() == Objective.Type.REACH) {
                    Location place = game.places().get(Places.quest(objective.target()));
                    if (place != null && place.getWorld().equals(player.getWorld())
                            && place.distanceSquared(player.getLocation()) <= radius * radius) {
                        game.journals().count(player, Objective.Type.REACH, Set.of(objective.target()));
                    }
                }
            }
        }
    }

    private void autoStart() {
        Location arena = game.places().get(Places.ARENA);
        if (arena != null && arena.isChunkLoaded()) {
            tasks.later(arena, 1, () -> {
                if (game != null && game.withering().hasPlayers(arena)) {
                    game.withering().start(arena);
                }
            });
        }
    }
}
