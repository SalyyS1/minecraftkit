package io.github.salyys1.seasons.core.fabric;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.exceptions.SimpleCommandExceptionType;
import io.github.salyys1.seasons.core.logic.Season;
import java.io.IOException;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;

/** {@code /season} shows the clock, {@code /season set <season>} moves it. */
final class SeasonCommand {

    private static final SimpleCommandExceptionType NOT_SAVED =
            new SimpleCommandExceptionType(Component.literal("The season changed but could not be saved"));

    private final SeasonCoreMod mod;

    SeasonCommand(SeasonCoreMod mod) {
        this.mod = mod;
    }

    LiteralArgumentBuilder<CommandSourceStack> build() {
        LiteralArgumentBuilder<CommandSourceStack> set = Commands.literal("set")
                .requires(Commands.hasPermission(Commands.LEVEL_GAMEMASTERS));
        for (Season season : Season.values()) {
            set.then(Commands.literal(season.id()).executes(context -> {
                try {
                    mod.begin(season);
                } catch (IOException problem) {
                    throw NOT_SAVED.create();
                }
                return answer(context.getSource());
            }));
        }
        return Commands.literal("season")
                .executes(context -> answer(context.getSource()))
                .then(set);
    }

    private int answer(CommandSourceStack source) {
        source.sendSuccess(() -> SeasonCoreMod.text(mod.now()), false);
        return Command.SINGLE_SUCCESS;
    }
}
