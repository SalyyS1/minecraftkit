package io.github.salyys1.seasons.lens;

import io.papermc.paper.plugin.lifecycle.event.types.LifecycleEvents;
import org.bukkit.plugin.java.JavaPlugin;

public final class SeasonLensPlugin extends JavaPlugin {

    private LensService lenses;

    @Override
    public void onEnable() {
        saveDefaultConfig();
        lenses = new LensService(this, LensSettings.read(getConfig()));
        lenses.start();
        getServer().getPluginManager().registerEvents(new LensListener(lenses), this);
        getLifecycleManager().registerEventHandler(LifecycleEvents.COMMANDS, event ->
                event.registrar().register(new LensCommand(lenses).build(), "Choose the season only you can see"));
    }

    @Override
    public void onDisable() {
        lenses.stop();
    }
}
