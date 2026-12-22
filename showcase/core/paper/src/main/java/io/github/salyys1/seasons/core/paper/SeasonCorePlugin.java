package io.github.salyys1.seasons.core.paper;

import io.github.salyys1.seasons.core.logic.ClockFile;
import io.github.salyys1.seasons.core.logic.Season;
import io.github.salyys1.seasons.core.logic.SeasonClock;
import io.papermc.paper.plugin.lifecycle.event.types.LifecycleEvents;
import java.io.IOException;
import java.io.UncheckedIOException;
import net.kyori.adventure.bossbar.BossBar;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.plugin.java.JavaPlugin;

/**
 * Runs the same way on Paper and Folia: nothing here touches a world or an entity, so the timer belongs
 * to the global region, the file belongs to the async scheduler, and the clock itself is immutable.
 */
public final class SeasonCorePlugin extends JavaPlugin implements Listener {

    private final BossBar bar = BossBar.bossBar(Component.empty(), 0, BossBar.Color.WHITE, BossBar.Overlay.NOTCHED_10);
    private ClockFile file;
    private volatile SeasonClock clock;

    @Override
    public void onEnable() {
        file = new ClockFile(getDataPath());
        try {
            clock = file.load(System.currentTimeMillis());
        } catch (IOException problem) {
            throw new UncheckedIOException(problem);
        }
        getServer().getPluginManager().registerEvents(this, this);
        getServer().getGlobalRegionScheduler().runAtFixedRate(this, task -> refreshBar(), 1, 20);
        getLifecycleManager().registerEventHandler(LifecycleEvents.COMMANDS, event ->
                event.registrar().register(new SeasonCommand(this).build(), "Shows or sets the season"));
    }

    @Override
    public void onDisable() {
        getServer().getOnlinePlayers().forEach(player -> player.hideBossBar(bar));
    }

    @EventHandler
    void onJoin(PlayerJoinEvent event) {
        event.getPlayer().showBossBar(bar);
    }

    SeasonClock.Moment now() {
        return clock.at(System.currentTimeMillis());
    }

    /** Safe from any thread, because Folia runs commands on the region of the player. */
    void begin(Season season) {
        SeasonClock changed = clock.startingWith(season, System.currentTimeMillis());
        clock = changed;
        refreshBar();
        getServer().getAsyncScheduler().runNow(this, task -> {
            try {
                file.save(changed);
            } catch (IOException problem) {
                getSLF4JLogger().error("Could not save the season clock", problem);
            }
        });
    }

    private void refreshBar() {
        SeasonClock.Moment moment = now();
        bar.name(text(moment));
        bar.progress(moment.progress());
        bar.color(switch (moment.season()) {
            case SPRING -> BossBar.Color.PINK;
            case SUMMER -> BossBar.Color.GREEN;
            case AUTUMN -> BossBar.Color.YELLOW;
            case WINTER -> BossBar.Color.BLUE;
        });
    }

    static Component text(SeasonClock.Moment moment) {
        return Component.text(moment.describe(), TextColor.color(moment.season().color()));
    }
}
