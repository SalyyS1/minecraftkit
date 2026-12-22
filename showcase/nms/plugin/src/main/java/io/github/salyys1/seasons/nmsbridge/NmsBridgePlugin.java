package io.github.salyys1.seasons.nmsbridge;

import io.github.salyys1.seasons.nmsbridge.api.BiomeTinter;
import io.papermc.paper.plugin.lifecycle.event.types.LifecycleEvents;
import org.bukkit.plugin.java.JavaPlugin;

public final class NmsBridgePlugin extends JavaPlugin {

    private TintService tints;

    @Override
    public void onEnable() {
        BiomeTinter tinter = new TinterLoader(getSLF4JLogger()).load(getServer().getMinecraftVersion());
        tints = new TintService(tinter);
        getServer().getPluginManager().registerEvents(tints, this);
        getServer().getScheduler().runTaskTimer(this, tints::tick, 1, 1);
        getLifecycleManager().registerEventHandler(LifecycleEvents.COMMANDS, event ->
                event.registrar().register(new TintCommand(tints, tinter).build(), "Colours the land for you alone"));
    }

    @Override
    public void onDisable() {
        tints.stop();
    }
}
