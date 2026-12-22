package io.github.salyys1.seasons.seasonblades;

import io.github.salyys1.seasons.common.config.PluginFiles;
import io.github.salyys1.seasons.common.fx.Slashes;
import io.github.salyys1.seasons.common.fx.Stage;
import io.github.salyys1.seasons.common.fx.Telegraphs;
import io.github.salyys1.seasons.common.mob.Mobs;
import io.github.salyys1.seasons.common.storage.Database;
import io.github.salyys1.seasons.common.storage.PlayerSessions;
import io.github.salyys1.seasons.common.storage.SessionListener;
import io.github.salyys1.seasons.common.task.Tasks;
import io.github.salyys1.seasons.common.text.Dialogs;
import io.github.salyys1.seasons.common.text.Messages;
import io.github.salyys1.seasons.seasonblades.api.SeasonBladesApi;
import io.github.salyys1.seasons.seasonblades.combat.Combat;
import io.github.salyys1.seasons.seasonblades.combat.CombatListener;
import io.github.salyys1.seasons.seasonblades.progress.ProfileStore;
import io.github.salyys1.seasons.seasonblades.skill.SkillCaster;
import io.github.salyys1.seasons.seasonblades.ui.Hud;
import io.github.salyys1.seasons.seasonblades.ui.Menus;
import io.papermc.paper.plugin.lifecycle.event.types.LifecycleEvents;
import io.papermc.paper.threadedregions.scheduler.ScheduledTask;
import java.io.IOException;
import java.sql.SQLException;
import java.util.logging.Level;
import org.bukkit.configuration.InvalidConfigurationException;
import org.bukkit.event.HandlerList;
import org.bukkit.plugin.ServicePriority;
import org.bukkit.plugin.java.JavaPlugin;

/**
 * Entry point. It wires the parts together and owns their lifetime.
 *
 * <p>The database lives as long as the plugin. Everything that depends on the config is one {@link Game}; a reload builds
 * a new one and throws the old one away, so no part can keep an outdated setting.
 */
public final class SeasonBlades extends JavaPlugin {
    /** All running parts that were built from one config snapshot. */
    record Game(
            BladesConfig config, Messages messages, PlayerSessions<Fighter> sessions, Fighters fighters,
            SkillCaster caster, Menus menus, Mobs mobs, Stage stage, ScheduledTask hudTimer, ScheduledTask saveTimer) {
    }

    private Tasks tasks;
    private Database database;
    private Game game;

    @Override
    public void onEnable() {
        tasks = new Tasks(this);
        try {
            database = Database.open(getDataPath().resolve("profiles.db"), "SeasonBlades-database", ProfileStore.MIGRATIONS);
            start(readConfig());
        } catch (IOException | SQLException | InvalidConfigurationException failure) {
            getLogger().log(Level.SEVERE, "SeasonBlades cannot start:\n" + failure.getMessage(), failure);
            getServer().getPluginManager().disablePlugin(this);
            return;
        }
        getLifecycleManager().registerEventHandler(LifecycleEvents.COMMANDS, event ->
                event.registrar().register(new BladesCommand(this).build(), "Season classes, skills and mobs"));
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
            loaded = readConfig();
        } catch (IOException | InvalidConfigurationException invalid) {
            return invalid.getMessage();
        }
        stop();
        start(loaded);
        return null;
    }

    private record Loaded(BladesConfig config, Messages messages) {
    }

    private Loaded readConfig() throws IOException, InvalidConfigurationException {
        PluginFiles files = new PluginFiles(this);
        BladesConfig config = BladesConfig.read(
                files.load("config.yml"), files.load("classes.yml"), files.load("tree.yml"), files.load("mobs.yml"));
        return new Loaded(config, Messages.load(files, config.language()));
    }

    private void start(Loaded loaded) {
        BladesConfig config = loaded.config();
        Messages messages = loaded.messages();
        Stage stage = new Stage(tasks);
        Slashes slashes = new Slashes(stage);
        Telegraphs telegraphs = new Telegraphs(stage);
        Mobs mobs = new Mobs(tasks, telegraphs);
        ProfileStore store = new ProfileStore(database);
        PlayerSessions<Fighter> sessions = new PlayerSessions<>(
                id -> store.load(id).thenApply(profile -> new Fighter(config, profile)),
                (id, fighter) -> store.save(id, fighter.profile()),
                player -> messages.send(player, "profile.failed"), tasks, getLogger());
        Fighters fighters = new Fighters(config, messages, sessions);
        Combat combat = new Combat(config, stage, tasks);
        SkillCaster caster = new SkillCaster(config, fighters, messages, combat, tasks, stage, slashes, telegraphs);
        Menus menus = new Menus(config, fighters, messages, new Dialogs(tasks));
        Hud hud = new Hud(config, fighters);

        getServer().getPluginManager().registerEvents(new SessionListener(sessions), this);
        getServer().getPluginManager().registerEvents(new CombatListener(config, fighters, combat, caster, slashes), this);
        getServer().getPluginManager().registerEvents(mobs, this);
        getServer().getServicesManager().register(SeasonBladesApi.class, fighters, this, ServicePriority.Normal);
        ScheduledTask hudTimer = tasks.global(Hud.PERIOD_TICKS, () ->
                getServer().getOnlinePlayers().forEach(player -> tasks.run(player, () -> hud.tick(player))));
        ScheduledTask saveTimer = tasks.global(config.autosaveTicks(), sessions::saveAll);
        getServer().getOnlinePlayers().forEach(sessions::load);
        game = new Game(config, messages, sessions, fighters, caster, menus, mobs, stage, hudTimer, saveTimer);
    }

    private void stop() {
        game.hudTimer().cancel();
        game.saveTimer().cancel();
        HandlerList.unregisterAll(this);
        getServer().getServicesManager().unregisterAll(this);
        game.mobs().clear();
        game.stage().clear();
        game.sessions().saveAll();
        game = null;
    }
}
