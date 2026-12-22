package io.github.salyys1.seasons.lens;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.LiteralMessage;
import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.exceptions.SimpleCommandExceptionType;
import com.mojang.brigadier.tree.LiteralCommandNode;
import io.papermc.paper.command.brigadier.CommandSourceStack;
import io.papermc.paper.command.brigadier.Commands;
import java.util.function.Function;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.entity.Player;

/** {@code /lens spring|summer|autumn|winter|off|status}. Works for the executing player only. */
final class LensCommand {

    private static final TextColor PAPER = TextColor.color(0xFFF8EC);

    private static final SimpleCommandExceptionType NOT_A_PLAYER =
            new SimpleCommandExceptionType(new LiteralMessage("Only a player can look through a lens"));

    private final LensService lenses;

    LensCommand(LensService lenses) {
        this.lenses = lenses;
    }

    LiteralCommandNode<CommandSourceStack> build() {
        LiteralArgumentBuilder<CommandSourceStack> root = Commands.literal("lens")
                .requires(source -> source.getSender().hasPermission("seasonlens.use"));
        for (Season season : Season.values()) {
            root.then(forViewer(season.id(), viewer -> {
                lenses.show(viewer, season);
                return Component.text(season.title() + " arrives, for your eyes only.", TextColor.color(season.color()));
            }));
        }
        root.then(forViewer("off", viewer ->
                Component.text(lenses.hide(viewer) ? "Back to the real season." : "Your lens is already off.", PAPER)));
        root.then(forViewer("status", viewer -> Component.text(status(viewer), PAPER)));
        return root.build();
    }

    /**
     * The executor is checked here and not in {@code requires}: requirements are tested while the command is
     * parsed, when {@code /execute as Mira run lens winter} still has the console as its source.
     */
    private static LiteralArgumentBuilder<CommandSourceStack> forViewer(String name, Function<Player, Component> action) {
        return Commands.literal(name).executes(context -> {
            if (!(context.getSource().getExecutor() instanceof Player viewer)) {
                throw NOT_A_PLAYER.create();
            }
            context.getSource().getSender().sendMessage(action.apply(viewer));
            return Command.SINGLE_SUCCESS;
        });
    }

    private String status(Player viewer) {
        return lenses.session(viewer)
                .map(session -> viewer.getName() + " sees " + (session.season() == null ? "the real world return" : session.season().title())
                        + ", " + session.shownBlocks() + " fake blocks on this client")
                .orElse(viewer.getName() + " sees the real world");
    }
}
