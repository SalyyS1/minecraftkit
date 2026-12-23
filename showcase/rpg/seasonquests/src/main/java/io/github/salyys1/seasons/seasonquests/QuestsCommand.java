package io.github.salyys1.seasons.seasonquests;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.arguments.IntegerArgumentType;
import com.mojang.brigadier.arguments.StringArgumentType;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.suggestion.SuggestionProvider;
import com.mojang.brigadier.tree.LiteralCommandNode;
import io.github.salyys1.seasons.common.text.MessageManager;
import io.github.salyys1.seasons.seasonquests.player.QuestJournal;
import io.github.salyys1.seasons.seasonquests.quest.QuestObjective;
import io.github.salyys1.seasons.seasonquests.world.PlaceManager;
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

    LiteralCommandNode<CommandSourceStack> buildQuests() {
        return Commands.literal("quests")
                .requires(source -> source.getSender().hasPermission("seasonquests.use"))
                .executes(asPlayer((game, player) -> game.dialogs().showLog(player)))
                .then(Commands.literal("track").executes(asPlayer(QuestsCommand::toggleTracker)))
                .then(Commands.literal("npc").requires(QuestsCommand::isAdmin)
                        .then(Commands.argument("npc", StringArgumentType.word())
                                .suggests(suggest(() -> plugin.game().config().npcs().keySet()))
                                .executes(this::placeNpc)
                                .then(Commands.literal("remove").executes(this::removeNpc))))
                .then(Commands.literal("place").requires(QuestsCommand::isAdmin)
                        .then(Commands.argument("place", StringArgumentType.word())
                                .suggests(suggest(this::placeNames))
                                .executes(this::setPlace)))
                .then(Commands.literal("petals").requires(QuestsCommand::isAdmin)
                        .then(Commands.argument("players", ArgumentTypes.players())
                                .then(Commands.argument("amount", IntegerArgumentType.integer(1, 1_000_000))
                                        .executes(this::givePetals))))
                .then(Commands.literal("reload").requires(QuestsCommand::isAdmin).executes(this::reload))
                .build();
    }

    LiteralCommandNode<CommandSourceStack> buildWithering() {
        return Commands.literal("withering")
                .requires(QuestsCommand::isAdmin)
                .then(Commands.literal("arena").executes(context -> {
                    plugin.game().places().set(PlaceManager.ARENA, context.getSource().getLocation().toBlockLocation().add(0.5, 0, 0.5));
                    return sendReply(context, "command.arena-set", MessageManager.asTag("radius", plugin.game().config().arena().radius()));
                }))
                .then(Commands.literal("start").executes(context -> {
                    Location arena = plugin.game().places().get(PlaceManager.ARENA);
                    if (arena == null) {
                        return sendReply(context, "command.arena-missing");
                    }
                    boolean started = plugin.game().withering().start(arena);
                    return sendReply(context, started ? "command.withering-started" : "command.withering-running");
                }))
                .then(Commands.literal("stop").executes(context -> {
                    plugin.game().withering().stop();
                    return sendReply(context, "command.withering-stopped");
                }))
                .build();
    }

    private static boolean isAdmin(CommandSourceStack source) {
        return source.getSender().hasPermission(ADMIN);
    }

    private Command<CommandSourceStack> asPlayer(BiConsumer<SeasonQuests.Game, Player> action) {
        return context -> {
            if (context.getSource().getExecutor() instanceof Player player) {
                action.accept(plugin.game(), player);
                return Command.SINGLE_SUCCESS;
            }
            return sendReply(context, "command.players-only");
        };
    }

    private static SuggestionProvider<CommandSourceStack> suggest(Supplier<Collection<String>> options) {
        return (context, builder) -> {
            options.get().stream().filter(option -> option.startsWith(builder.getRemainingLowerCase())).forEach(builder::suggest);
            return builder.buildFuture();
        };
    }

    private int sendReply(CommandContext<CommandSourceStack> context, String key, TagResolver... values) {
        plugin.game().messages().send(context.getSource().getSender(), key, values);
        return Command.SINGLE_SUCCESS;
    }

    private static void toggleTracker(SeasonQuests.Game game, Player player) {
        QuestJournal journal = game.journals().getJournal(player);
        if (journal != null) {
            journal.toggleTracked();
            game.messages().send(player, journal.isTracked() ? "command.tracker-on" : "command.tracker-off");
        }
    }

    private int placeNpc(CommandContext<CommandSourceStack> context) {
        String id = StringArgumentType.getString(context, "npc");
        if (!plugin.game().config().npcs().containsKey(id)) {
            return sendReply(context, "command.unknown", MessageManager.asTag("id", id));
        }
        plugin.game().places().set(PlaceManager.npcKey(id), context.getSource().getLocation());
        plugin.game().npcs().removeNow(id);
        return sendReply(context, "command.npc-placed", MessageManager.asTag("npc", id));
    }

    private int removeNpc(CommandContext<CommandSourceStack> context) {
        String id = StringArgumentType.getString(context, "npc");
        plugin.game().npcs().removeNow(id);
        boolean removed = plugin.game().places().remove(PlaceManager.npcKey(id));
        return sendReply(context, removed ? "command.npc-removed" : "command.unknown", MessageManager.asTag("npc", id), MessageManager.asTag("id", id));
    }

    /** Every place that a quest wants the player to reach. */
    private List<String> placeNames() {
        return plugin.game().config().book().getAll().stream().flatMap(quest -> quest.objectives().stream())
                .filter(objective -> objective.type() == QuestObjective.Type.REACH).map(QuestObjective::target).distinct().toList();
    }

    private int setPlace(CommandContext<CommandSourceStack> context) {
        String name = StringArgumentType.getString(context, "place");
        if (!placeNames().contains(name)) {
            return sendReply(context, "command.unknown", MessageManager.asTag("id", name));
        }
        plugin.game().places().set(PlaceManager.questKey(name), context.getSource().getLocation());
        return sendReply(context, "command.place-set", MessageManager.asTag("place", name));
    }

    private int givePetals(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        int amount = IntegerArgumentType.getInteger(context, "amount");
        for (Player player : context.getArgument("players", PlayerSelectorArgumentResolver.class).resolve(context.getSource())) {
            plugin.game().journals().giveReward(player, amount, 0, "command");
        }
        return sendReply(context, "command.petals-given", MessageManager.asTag("amount", amount));
    }

    private int reload(CommandContext<CommandSourceStack> context) {
        String problems = plugin.reload();
        return problems == null
                ? sendReply(context, "command.reloaded")
                : sendReply(context, "command.reload-failed", MessageManager.asTag("problems", problems));
    }
}
