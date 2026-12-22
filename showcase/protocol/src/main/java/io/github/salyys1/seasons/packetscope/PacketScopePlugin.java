package io.github.salyys1.seasons.packetscope;

import io.papermc.paper.plugin.lifecycle.event.types.LifecycleEvents;
import org.bukkit.plugin.java.JavaPlugin;

public final class PacketScopePlugin extends JavaPlugin {

    private static final String BUILT_FOR = "1.21.11";

    private ScopeService scopes;

    @Override
    public void onEnable() {
        String running = getServer().getMinecraftVersion();
        if (!running.equals(BUILT_FOR)) {
            throw new IllegalStateException("PacketScope is built for Minecraft " + BUILT_FOR + ", this server runs " + running);
        }
        PacketNames names = new PacketNames();
        getSLF4JLogger().info("Knows {} play packets to the client and {} from it",
                names.count(Phase.PLAY, Direction.OUT), names.count(Phase.PLAY, Direction.IN));
        scopes = new ScopeService(names);
        getServer().getPluginManager().registerEvents(scopes, this);
        getServer().getScheduler().runTaskTimer(this, scopes::everySecond, 20, 20);
        getServer().getScheduler().runTaskTimer(this, scopes::refreshOutlines, 10, 10);
        getLifecycleManager().registerEventHandler(LifecycleEvents.COMMANDS, event ->
                event.registrar().register(new PacketsCommand(scopes).build(), "Shows the packets of your own connection"));
    }

    @Override
    public void onDisable() {
        if (scopes != null) {
            scopes.stop();
        }
    }
}
