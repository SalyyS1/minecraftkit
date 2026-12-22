package io.github.salyys1.seasons.core.fabric;

import io.github.salyys1.seasons.core.logic.ClockFile;
import io.github.salyys1.seasons.core.logic.Season;
import io.github.salyys1.seasons.core.logic.SeasonClock;
import java.io.IOException;
import java.io.UncheckedIOException;
import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.fabricmc.fabric.api.networking.v1.ServerPlayConnectionEvents;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerBossEvent;
import net.minecraft.world.BossEvent;

/** The Fabric shell. Unlike Folia, Fabric has one server thread, so everything happens right on it. */
public final class SeasonCoreMod implements ModInitializer {

    private final ServerBossEvent bar =
            new ServerBossEvent(Component.empty(), BossEvent.BossBarColor.WHITE, BossEvent.BossBarOverlay.NOTCHED_10);
    private final ClockFile file = new ClockFile(FabricLoader.getInstance().getConfigDir().resolve("seasoncore"));
    private SeasonClock clock;

    @Override
    public void onInitialize() {
        try {
            clock = file.load(System.currentTimeMillis());
        } catch (IOException problem) {
            throw new UncheckedIOException(problem);
        }
        CommandRegistrationCallback.EVENT.register((dispatcher, registries, environment) ->
                dispatcher.register(new SeasonCommand(this).build()));
        ServerTickEvents.END_SERVER_TICK.register(this::everySecond);
        ServerPlayConnectionEvents.JOIN.register((connection, sender, server) -> bar.addPlayer(connection.player));
        ServerPlayConnectionEvents.DISCONNECT.register((connection, server) -> bar.removePlayer(connection.player));
    }

    SeasonClock.Moment now() {
        return clock.at(System.currentTimeMillis());
    }

    void begin(Season season) throws IOException {
        clock = clock.startingWith(season, System.currentTimeMillis());
        refreshBar();
        file.save(clock);
    }

    private void everySecond(MinecraftServer server) {
        if (server.getTickCount() % 20 == 0) {
            refreshBar();
        }
    }

    private void refreshBar() {
        SeasonClock.Moment moment = now();
        bar.setName(text(moment));
        bar.setProgress(moment.progress());
        bar.setColor(switch (moment.season()) {
            case SPRING -> BossEvent.BossBarColor.PINK;
            case SUMMER -> BossEvent.BossBarColor.GREEN;
            case AUTUMN -> BossEvent.BossBarColor.YELLOW;
            case WINTER -> BossEvent.BossBarColor.BLUE;
        });
    }

    static Component text(SeasonClock.Moment moment) {
        return Component.literal(moment.describe()).withColor(moment.season().color());
    }
}
