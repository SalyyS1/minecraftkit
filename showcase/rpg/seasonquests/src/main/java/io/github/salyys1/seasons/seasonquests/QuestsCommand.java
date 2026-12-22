package io.github.salyys1.seasons.seasonquests;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.arguments.IntegerArgumentType;
import com.mojang.brigadier.arguments.StringArgumentType;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.suggestion.SuggestionProvider;
import com.mojang.brigadier.tree.LiteralCommandNode;
import io.github.salyys1.seasons.common.text.Messages;
import io.github.salyys1.seasons.seasonquests.player.Journal;
import io.github.salyys1.seasons.seasonquests.quest.Objective;
import io.github.salyys1.seasons.seasonquests.world.Places;
import io.papermc.paper.command.brigadier.CommandSourceStack;
import io.papermc.paper.command.brigadier.Commands;
import io.papermc.paper.command.brigadier.argument.ArgumentTypes;
import io.papermc.paper.command.brigadier.argument.resolvers.selector.PlayerSelectorArgumentResolver;
import java.util.Collection;
import java.util.List;
import java.util.function.BiConsumer;
import java.util.function.Supplier;
import net.kyori.adventure.text.minimessage.tag.resolver.TagResolver;
import org.bukkit.Location;
import org.bukkit.entity.Player;

/** The /quests and /withering commands. */
final class QuestsCommand {
    private static final String ADMIN = "seasonquests.admin";

    private final SeasonQuests plugin;

    QuestsCommand(SeasonQuests plugin) {
        this.plugin = plugin;
    }

    LiteralCommandNode<CommandSourceStack> quests() {
        return Commands.literal("quests")
                .requires(source -> source.getSender().hasPermission("seasonquests.use"))
                .executes(player((game, player) -> game.dialogs().showLog(player)))
                .then(Commands.literal("track").executes(player(QuestsCommand::toggleTracker)))
                .then(Commands.literal("npc").requires(QuestsCommand::isAdmin)
                        .then(Commands.argument("npc", StringArgumentType.word())
                                .suggests(options(() -> plugin.game().config().npcs().keySet()))
                                .executes(this::placeNpc)
                                .then(Commands.literal("remove").executes(this::removeNpc))))
                .then(Commands.literal("place").requires(QuestsCommand::isAdmin)
                        .then(Commands.argument("place", StringArgumentType.word())
                                .suggests(options(this::placeNames))
                                .executes(this::setPlace)))
                .then(Commands.literal("petals").requires(QuestsCommand::isAdmin)
                        .then(Commands.argument("players", ArgumentTypes.players())
                                .then(Commands.argument("amount", IntegerArgumentType.integer(1, 1_000_000))
                                        .executes(this::givePetals))))
                .then(Commands.literal("reload").requires(QuestsCommand::isAdmin).executes(this::reload))
                .build();
    }

    LiteralCommandNode<CommandSourceStack> withering() {
        return Commands.literal("withering")
                .requires(QuestsCommand::isAdmin)
                .then(Commands.literal("arena").executes(context -> {
                    plugin.game().places().set(Places.ARENA, context.getSource().getLocation().toBlockLocation().add(0.5, 0, 0.5));
                    return reply(context, "command.arena-set", Messages.value("radius", plugin.game().config().arena().radius()));
                }))
                .then(Commands.literal("start").executes(context -> {
                    Location arena = plugin.game().places().get(Places.ARENA);
                    if (arena == null) {
                        return reply(context, "command.arena-missing");
                    }
                    boolean started = plugin.game().withering().start(arena);
                    return reply(context, started ? "command.withering-started" : "command.withering-running");
                }))
                .then(Commands.literal("stop").executes(context -> {
                    plugin.game().withering().stop();
                    return reply(context, "command.withering-stopped");
                }))
                .build();
    }

    private static boolean isAdmin(CommandSourceStack source) {
        return source.getSender().hasPermission(ADMIN);
    }

    private Command<CommandSourceStack> player(BiConsumer<SeasonQuests.Game, Player> action) {
        return context -> {
            if (context.getSource().getExecutor() instanceof Player player) {
                action.accept(plugin.game(), player);
                return Command.SINGLE_SUCCESS;
            }
            return reply(context, "command.players-only");
        };
    }

    private static SuggestionProvider<CommandSourceStack> options(Supplier<Collection<String>> options) {
        return (context, builder) -> {
            options.get().stream().filter(option -> option.startsWith(builder.getRemainingLowerCase())).forEach(builder::suggest);
            return builder.buildFuture();
        };
    }

    private int reply(CommandContext<CommandSourceStack> context, String key, TagResolver... values) {
        plugin.game().messages().send(context.getSource().getSender(), key, values);
        return Command.SINGLE_SUCCESS;
    }

    private static void toggleTracker(SeasonQuests.Game game, Player player) {
        Journal journal = game.journals().of(player);
        if (journal != null) {
            journal.toggleTracked();
            game.messages().send(player, journal.tracked() ? "command.tracker-on" : "command.tracker-off");
        }
    }

    private int placeNpc(CommandContext<CommandSourceStack> context) {
        String id = StringArgumentType.getString(context, "npc");
        if (!plugin.game().config().npcs().containsKey(id)) {
            return reply(context, "command.unknown", Messages.value("id", id));
        }
        plugin.game().places().set(Places.npc(id), context.getSource().getLocation());
        plugin.game().npcs().removeNow(id);
        return reply(context, "command.npc-placed", Messages.value("npc", id));
    }

    private int removeNpc(CommandContext<CommandSourceStack> context) {
        String id = StringArgumentType.getString(context, "npc");
        plugin.game().npcs().removeNow(id);
        boolean removed = plugin.game().places().remove(Places.npc(id));
        return reply(context, removed ? "command.npc-removed" : "command.unknown", Messages.value("npc", id), Messages.value("id", id));
    }

    /** Every place that a quest wants the player to reach. */
    private List<String> placeNames() {
        return plugin.game().config().book().all().stream().flatMap(quest -> quest.objectives().stream())
                .filter(objective -> objective.type() == Objective.Type.REACH).map(Objective::target).distinct().toList();
    }

    private int setPlace(CommandContext<CommandSourceStack> context) {
        String name = StringArgumentType.getString(context, "place");
        if (!placeNames().contains(name)) {
            return reply(context, "command.unknown", Messages.value("id", name));
        }
        plugin.game().places().set(Places.quest(name), context.getSource().getLocation());
        return reply(context, "command.place-set", Messages.value("place", name));
    }

    private int givePetals(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        int amount = IntegerArgumentType.getInteger(context, "amount");
        for (Player player : context.getArgument("players", PlayerSelectorArgumentResolver.class).resolve(context.getSource())) {
            plugin.game().journals().reward(player, amount, 0, "command");
        }
        return reply(context, "command.petals-given", Messages.value("amount", amount));
    }

    private int reload(CommandContext<CommandSourceStack> context) {
        String problems = plugin.reload();
        return problems == null
                ? reply(context, "command.reloaded")
                : reply(context, "command.reload-failed", Messages.value("problems", problems));
    }
}
