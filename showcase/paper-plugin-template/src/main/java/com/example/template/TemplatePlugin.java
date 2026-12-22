package com.example.template;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.tree.LiteralCommandNode;
import io.papermc.paper.command.brigadier.CommandSourceStack;
import io.papermc.paper.command.brigadier.Commands;
import io.papermc.paper.plugin.lifecycle.event.types.LifecycleEvents;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.logging.Level;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import org.bukkit.command.CommandSender;
import org.bukkit.configuration.InvalidConfigurationException;
import org.bukkit.configuration.file.YamlConfiguration;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.plugin.java.JavaPlugin;

/** Entry point: reads the settings, registers one command and one listener. */
public final class TemplatePlugin extends JavaPlugin implements Listener {
    private final Cooldowns cooldowns = new Cooldowns(System::currentTimeMillis);
    private Settings settings;

    @Override
    public void onEnable() {
        try {
            settings = readSettings();
        } catch (IOException | InvalidConfigurationException problem) {
            getLogger().log(Level.SEVERE, "Cannot start: " + problem.getMessage());
            getServer().getPluginManager().disablePlugin(this);
            return;
        }
        getServer().getPluginManager().registerEvents(this, this);
        getLifecycleManager().registerEventHandler(LifecycleEvents.COMMANDS, event ->
                event.registrar().register(command(), "Says hello"));
    }

    private Settings readSettings() throws IOException, InvalidConfigurationException {
        saveDefaultConfig();
        // Not reloadConfig(): that one only logs a broken file and carries on with defaults.
        YamlConfiguration yaml = new YamlConfiguration();
        Path file = getDataPath().resolve("config.yml");
        yaml.loadFromString(Files.readString(file));
        return Settings.read(yaml);
    }

    private LiteralCommandNode<CommandSourceStack> command() {
        return Commands.literal("hello")
                .requires(source -> source.getSender().hasPermission("template.hello"))
                .executes(this::hello)
                .then(Commands.literal("reload")
                        .requires(source -> source.getSender().hasPermission("template.reload"))
                        .executes(this::reload))
                .build();
    }

    private int hello(CommandContext<CommandSourceStack> context) {
        CommandSender sender = context.getSource().getSender();
        if (sender instanceof Player player) {
            long left = cooldowns.tryStart(player.getUniqueId(), settings.cooldownSeconds() * 1000L);
            if (left > 0) {
                player.sendMessage(Component.text("Wait " + (left + 999) / 1000 + " s.", NamedTextColor.GRAY));
                return 0;
            }
        }
        sender.sendMessage(settings.greet(sender.getName()));
        return Command.SINGLE_SUCCESS;
    }

    /** Swaps the settings only when the new file is valid. */
    private int reload(CommandContext<CommandSourceStack> context) {
        CommandSender sender = context.getSource().getSender();
        try {
            settings = readSettings();
        } catch (IOException | InvalidConfigurationException problem) {
            sender.sendMessage(Component.text("Nothing changed. " + problem.getMessage(), NamedTextColor.RED));
            return 0;
        }
        sender.sendMessage(Component.text("Reloaded.", NamedTextColor.GREEN));
        return Command.SINGLE_SUCCESS;
    }

    @EventHandler
    public void onQuit(PlayerQuitEvent event) {
        cooldowns.forget(event.getPlayer().getUniqueId());
    }
}
