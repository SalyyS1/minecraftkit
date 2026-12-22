package io.github.salyys1.seasons.core.paper;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.tree.LiteralCommandNode;
import io.github.salyys1.seasons.core.logic.Season;
import io.papermc.paper.command.brigadier.CommandSourceStack;
import io.papermc.paper.command.brigadier.Commands;

/** {@code /season} shows the clock, {@code /season set <season>} moves it. */
final class SeasonCommand {

    private final SeasonCorePlugin plugin;

    SeasonCommand(SeasonCorePlugin plugin) {
        this.plugin = plugin;
    }

    LiteralCommandNode<CommandSourceStack> build() {
        LiteralArgumentBuilder<CommandSourceStack> set = Commands.literal("set")
                .requires(source -> source.getSender().hasPermission("seasoncore.set"));
        for (Season season : Season.values()) {
            set.then(Commands.literal(season.id()).executes(context -> {
                plugin.begin(season);
                return answer(context.getSource());
            }));
        }
        return Commands.literal("season")
                .executes(context -> answer(context.getSource()))
                .then(set)
                .build();
    }

    private int answer(CommandSourceStack source) {
        source.getSender().sendMessage(SeasonCorePlugin.text(plugin.now()));
        return Command.SINGLE_SUCCESS;
    }
}
