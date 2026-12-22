package io.github.salyys1.seasons.nmsbridge;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.LiteralMessage;
import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.exceptions.SimpleCommandExceptionType;
import com.mojang.brigadier.tree.LiteralCommandNode;
import io.github.salyys1.seasons.nmsbridge.api.BiomeTinter;
import io.papermc.paper.command.brigadier.CommandSourceStack;
import io.papermc.paper.command.brigadier.Commands;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.entity.Player;

/** {@code /tint <season>|off|info}. Seasons work for the executing player only. */
final class TintCommand {

    private static final TextColor PAPER = TextColor.color(0xFFF8EC);

    private static final SimpleCommandExceptionType NOT_A_PLAYER =
            new SimpleCommandExceptionType(new LiteralMessage("Only a player can see a tint"));

    private final TintService tints;
    private final BiomeTinter tinter;

    TintCommand(TintService tints, BiomeTinter tinter) {
        this.tints = tints;
        this.tinter = tinter;
    }

    LiteralCommandNode<CommandSourceStack> build() {
        LiteralArgumentBuilder<CommandSourceStack> root = Commands.literal("tint")
                .requires(source -> source.getSender().hasPermission("nmsbridge.use"));
        for (Season season : Season.values()) {
            root.then(Commands.literal(season.id()).executes(context -> {
                tints.show(viewer(context), season);
                String text = tinter.works() ? " colours the land, only for you." : " brings its weather, but this server version has no biome colours.";
                return answer(context, Component.text(season.title() + text, TextColor.color(season.color())));
            }));
        }
        root.then(Commands.literal("off").executes(context -> {
            tints.clear(viewer(context));
            return answer(context, Component.text("Back to the real colours.", PAPER));
        }));
        root.then(Commands.literal("info").executes(context ->
                answer(context, Component.text("Biome colours: " + tinter.name(), PAPER))));
        return root.build();
    }

    /** Checked here and not in {@code requires}, which runs before {@code /execute as} has changed the source. */
    private static Player viewer(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        if (context.getSource().getExecutor() instanceof Player viewer) {
            return viewer;
        }
        throw NOT_A_PLAYER.create();
    }

    private static int answer(CommandContext<CommandSourceStack> context, Component text) {
        context.getSource().getSender().sendMessage(text);
        return Command.SINGLE_SUCCESS;
    }
}
