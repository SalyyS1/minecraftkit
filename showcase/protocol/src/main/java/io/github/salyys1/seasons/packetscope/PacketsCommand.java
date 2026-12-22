package io.github.salyys1.seasons.packetscope;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.LiteralMessage;
import com.mojang.brigadier.arguments.StringArgumentType;
import com.mojang.brigadier.builder.LiteralArgumentBuilder;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.exceptions.SimpleCommandExceptionType;
import com.mojang.brigadier.tree.LiteralCommandNode;
import io.papermc.paper.command.brigadier.CommandSourceStack;
import io.papermc.paper.command.brigadier.Commands;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.entity.Player;

/**
 * {@code /packets top [in|out|all] [part of a name]}, {@code /packets stop}, {@code /packets glow}.
 * Always about the connection of the executing player, never about somebody else's.
 */
final class PacketsCommand {

    private static final SimpleCommandExceptionType NOT_A_PLAYER =
            new SimpleCommandExceptionType(new LiteralMessage("Only a player has a connection to look at"));
    private static final TextColor PAPER = TextColor.color(0xFFF8EC);

    private final ScopeService scopes;

    PacketsCommand(ScopeService scopes) {
        this.scopes = scopes;
    }

    LiteralCommandNode<CommandSourceStack> build() {
        LiteralArgumentBuilder<CommandSourceStack> top = Commands.literal("top")
                .executes(context -> watch(context, PacketFilter.ALL));
        top.then(direction("in", Direction.IN)).then(direction("out", Direction.OUT)).then(direction("all", null));
        return Commands.literal("packets")
                .requires(source -> source.getSender().hasPermission("packetscope.use"))
                .then(top)
                .then(Commands.literal("stop").executes(context ->
                        answer(context, scopes.stopWatching(viewer(context)) ? "PacketScope closed." : "PacketScope is not open.")))
                .then(Commands.literal("glow").executes(context ->
                        answer(context, scopes.toggleOutlines(viewer(context)) ? "Outlines on, for you only." : "Outlines off.")))
                .build();
    }

    private LiteralArgumentBuilder<CommandSourceStack> direction(String name, Direction direction) {
        return Commands.literal(name)
                .executes(context -> watch(context, new PacketFilter(direction, "")))
                .then(Commands.argument("name", StringArgumentType.word()).executes(context ->
                        watch(context, new PacketFilter(direction, StringArgumentType.getString(context, "name")))));
    }

    private int watch(CommandContext<CommandSourceStack> context, PacketFilter filter) throws CommandSyntaxException {
        scopes.watch(viewer(context), filter);
        return answer(context, "Counting your own packets. /packets stop closes the list.");
    }

    /** Checked here and not in {@code requires}, which runs before {@code /execute as} has changed the source. */
    private static Player viewer(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        if (context.getSource().getExecutor() instanceof Player viewer) {
            return viewer;
        }
        throw NOT_A_PLAYER.create();
    }

    private static int answer(CommandContext<CommandSourceStack> context, String text) {
        context.getSource().getSender().sendMessage(Component.text(text, PAPER));
        return Command.SINGLE_SUCCESS;
    }
}
