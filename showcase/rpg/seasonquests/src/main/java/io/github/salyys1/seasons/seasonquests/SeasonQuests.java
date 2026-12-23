package io.github.salyys1.seasons.seasonquests;

import io.github.salyys1.seasons.common.config.PluginFiles;
import io.github.salyys1.seasons.common.fx.DisplaySpawner;
import io.github.salyys1.seasons.common.fx.GroundWarnings;
import io.github.salyys1.seasons.common.mob.MobSpawner;
import io.github.salyys1.seasons.common.storage.Database;
import io.github.salyys1.seasons.common.storage.PlayerSessions;
import io.github.salyys1.seasons.common.storage.SessionListener;
import io.github.salyys1.seasons.common.task.TaskScheduler;
import io.github.salyys1.seasons.common.text.DialogHelper;
import io.github.salyys1.seasons.common.text.MessageManager;
import io.github.salyys1.seasons.seasonquests.arena.WitheringEvent;
import io.github.salyys1.seasons.seasonquests.player.JournalManager;
import io.github.salyys1.seasons.seasonquests.player.JournalStore;
import io.github.salyys1.seasons.seasonquests.player.QuestJournal;
import io.github.salyys1.seasons.seasonquests.quest.Quest;
import io.github.salyys1.seasons.seasonquests.quest.QuestObjective;
import io.github.salyys1.seasons.seasonquests.ui.QuestDialogs;
import io.github.salyys1.seasons.seasonquests.ui.QuestSidebar;
import io.github.salyys1.seasons.seasonquests.world.NpcManager;
import io.github.salyys1.seasons.seasonquests.world.PlaceManager;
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
            QuestsConfig config, MessageManager messages, PlayerSessions<QuestJournal> sessions, JournalManager journals,
            QuestDialogs dialogs, QuestSidebar tracker, PlaceManager places, NpcManager npcs, WitheringEvent withering, MobSpawner mobs,
            DisplaySpawner stage, List<ScheduledTask> timers) {
    }

    private TaskScheduler tasks;
    private Database database;
    private Game game;

    @Override
    public void onEnable() {
        tasks = new TaskScheduler(this);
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
            event.registrar().register(command.buildQuests(), "Quest log, daily quests and petals", List.of("quest"));
            event.registrar().register(command.buildWithering(), "The Withering arena event");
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

    private record Loaded(QuestsConfig config, MessageManager messages, PlaceManager places) {
    }

    private Loaded readFiles() throws IOException, InvalidConfigurationException {
        PluginFiles files = new PluginFiles(this);
        QuestsConfig config = QuestsConfig.read(
                files.load("config.yml"), files.load("npcs.yml"), files.load("quests.yml"), files.load("arena.yml"));
        PlaceManager places = PlaceManager.load(getDataPath().resolve("places.yml"), getServer(), tasks, getLogger());
        return new Loaded(config, MessageManager.load(files, config.language()), places);
    }

    private void start(Loaded loaded) {
        QuestsConfig config = loaded.config();
        MessageManager messages = loaded.messages();
        PlaceManager places = loaded.places();
        DisplaySpawner stage = new DisplaySpawner(tasks);
        GroundWarnings telegraphs = new GroundWarnings(stage);
        MobSpawner mobs = new MobSpawner(tasks, telegraphs);
        JournalStore store = new JournalStore(database);
        PlayerSessions<QuestJournal> sessions = new PlayerSessions<>(
                id -> store.load(id).thenApply(QuestJournal::new),
                (id, journal) -> store.save(id, journal.getData()),
                player -> messages.send(player, "journal.failed"), tasks, getLogger());
        JournalManager journals = new JournalManager(sessions, config.book(), messages, BladesBridge.find(getServer()), config.zone());
        QuestDialogs dialogs = new QuestDialogs(config.book(), journals, messages, new DialogHelper(tasks), config.npcs());
        QuestSidebar tracker = new QuestSidebar(getServer(), journals, messages);
        NpcManager npcs = new NpcManager(this, tasks, config.npcs(), places, config.book(), journals, messages);
        WitheringEvent withering = new WitheringEvent(config.arena(), journals, messages, tasks, stage, telegraphs, mobs);

        for (Listener listener : List.of(
                new SessionListener(sessions), new QuestListener(journals, dialogs, tracker), mobs, withering)) {
            getServer().getPluginManager().registerEvents(listener, this);
        }
        List<ScheduledTask> timers = new ArrayList<>();
        timers.add(tasks.runGlobalTimer(NpcManager.PERIOD_TICKS, npcs::tick));
        timers.add(tasks.runGlobalTimer(config.autosaveTicks(), sessions::saveAll));
        timers.add(tasks.runGlobalTimer(PLAYER_PERIOD, () -> getServer().getOnlinePlayers().forEach(player ->
                tasks.run(player, () -> updatePlayer(player)))));
        if (config.arena().autoStartMinutes() > 0) {
            timers.add(tasks.runGlobalTimer(config.arena().autoStartMinutes() * 60L * 20L, this::autoStart));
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
        QuestJournal journal = game == null ? null : game.journals().getJournal(player);
        if (journal == null) {
            return;
        }
        game.journals().countItems(player, journal);
        visitPlaces(player, journal);
        game.tracker().update(player);
    }

    private void visitPlaces(Player player, QuestJournal journal) {
        double radius = game.config().placeRadius();
        for (Quest quest : game.journals().getActive(journal)) {
            for (QuestObjective objective : quest.objectives()) {
                if (objective.type() == QuestObjective.Type.REACH) {
                    Location place = game.places().get(PlaceManager.questKey(objective.target()));
                    if (place != null && place.getWorld().equals(player.getWorld())
                            && place.distanceSquared(player.getLocation()) <= radius * radius) {
                        game.journals().count(player, QuestObjective.Type.REACH, Set.of(objective.target()));
                    }
                }
            }
        }
    }

    private void autoStart() {
        Location arena = game.places().get(PlaceManager.ARENA);
        if (arena != null && arena.isChunkLoaded()) {
            tasks.runLater(arena, 1, () -> {
                if (game != null && game.withering().hasPlayers(arena)) {
                    game.withering().start(arena);
                }
            });
        }
    }
}
