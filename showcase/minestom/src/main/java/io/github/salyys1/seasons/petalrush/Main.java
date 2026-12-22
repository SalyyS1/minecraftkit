package io.github.salyys1.seasons.petalrush;

import net.kyori.adventure.text.Component;
import net.minestom.server.Auth;
import net.minestom.server.MinecraftServer;
import net.minestom.server.command.builder.Command;
import net.minestom.server.entity.Player;
import net.minestom.server.event.player.AsyncPlayerConfigurationEvent;
import net.minestom.server.event.server.ServerListPingEvent;
import net.minestom.server.instance.InstanceContainer;
import net.minestom.server.ping.Status;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.file.Path;
import java.util.Random;

/** Starts the server: settings, map, packs, game, network. */
public final class Main {
    private static final Logger LOG;

    static {
        // Minestom reads its settings when its first class loads.
        System.setProperty("minestom.chunk-view-distance", System.getProperty("minestom.chunk-view-distance", "10"));
        System.setProperty("org.slf4j.simpleLogger.showDateTime", "true");
        System.setProperty("org.slf4j.simpleLogger.dateTimeFormat", "HH:mm:ss");
        System.setProperty("org.slf4j.simpleLogger.showThreadName", "false");
        System.setProperty("org.slf4j.simpleLogger.showShortLogName", "true");
        // One warning for each kind of sign, chest or banner in the map. Island handles them.
        System.setProperty("org.slf4j.simpleLogger.log.net.minestom.server.instance.block.BlockManager", "error");
        LOG = LoggerFactory.getLogger("PetalRush");
    }

    private Main() {
    }

    public static void main(String[] args) throws IOException {
        long began = System.nanoTime();
        Config config;
        try {
            config = Config.load(Path.of("petal-rush.properties"));
        } catch (IllegalArgumentException e) {
            LOG.error("petal-rush.properties: {}", e.getMessage());
            System.exit(1);
            return;
        }
        start(config);
        LOG.info("Ready in {} ms on {}:{}. Type stop to close the server.", (System.nanoTime() - began) / 1_000_000, config.address(), config.port());
        if (config.openWithoutLogin()) LOG.warn("login=offline on an address that others can reach: anybody can join under any name. Use mojang or velocity.");
        console();
    }

    static Game start(Config config) throws IOException {
        MinecraftServer server = MinecraftServer.init(switch (config.login()) {
            case MOJANG -> new Auth.Online();
            case VELOCITY -> new Auth.Velocity(config.velocitySecret());
            case OFFLINE -> new Auth.Offline();
        });
        MinecraftServer.setBrandName("Petal Rush (Minestom)");
        InstanceContainer island = Island.load(MinecraftServer.process());
        Game game = new Game(MinecraftServer.process(), island, config, new Random());
        Packs packs = config.packs() ? new Packs(config) : null;

        MinecraftServer.getGlobalEventHandler().addListener(AsyncPlayerConfigurationEvent.class, event -> {
            Player player = event.getPlayer();
            Texts texts = Texts.of(player.getLocale());
            if (game.full()) {
                player.kick(texts.text("full"));
                return;
            }
            // The player waits here until the packs are loaded, then the world appears.
            if (packs != null && event.isFirstConfig()) player.sendResourcePacks(packs.request(texts.text("pack.prompt")));
            event.setSpawningInstance(island);
            player.setRespawnPoint(game.arrival());
        });
        MinecraftServer.getGlobalEventHandler().addListener(ServerListPingEvent.class, event -> event.setStatus(Status.builder()
                .description(Component.text("Petal Rush", Effects.PINK).append(Component.text("  \u273f  Four Seasons", Effects.PAPER)))
                .playerInfo(MinecraftServer.getConnectionManager().getOnlinePlayerCount(), config.maxPlayers()).build()));

        Command ready = new Command("ready");
        ready.setDefaultExecutor((sender, context) -> {
            if (sender instanceof Player player) game.ready(player);
        });
        Command help = new Command("help", "menu");
        help.setDefaultExecutor((sender, context) -> {
            if (sender instanceof Player player) game.menu(player);
        });
        MinecraftServer.getCommandManager().register(ready, help);

        // Runs for the word stop, for Ctrl+C and for a stop by systemd or Docker.
        MinecraftServer.getSchedulerManager().buildShutdownTask(() -> {
            game.close();
            if (packs != null) packs.close();
        });
        server.start(config.address(), config.port());
        return game;
    }

    private static void console() {
        Thread.ofPlatform().daemon().name("Console").start(() -> {
            try (BufferedReader in = new BufferedReader(new InputStreamReader(System.in))) {
                for (String line = in.readLine(); line != null; line = in.readLine()) {
                    if (line.strip().equalsIgnoreCase("stop")) System.exit(0);
                    else if (!line.isBlank()) LOG.info("The only console command is: stop");
                }
            } catch (IOException e) {
                LOG.warn("The console is closed: {}", e.toString());
            }
        });
    }
}
