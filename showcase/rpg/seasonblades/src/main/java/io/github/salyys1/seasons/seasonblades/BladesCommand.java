package io.github.salyys1.seasons.seasonblades;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.arguments.IntegerArgumentType;
import com.mojang.brigadier.arguments.StringArgumentType;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import com.mojang.brigadier.suggestion.SuggestionProvider;
import com.mojang.brigadier.tree.LiteralCommandNode;
import io.github.salyys1.seasons.common.Season;
import io.github.salyys1.seasons.common.mob.MobSpec;
import io.github.salyys1.seasons.common.text.Messages;
import io.github.salyys1.seasons.seasonblades.skill.SkillSpec;
import io.papermc.paper.command.brigadier.CommandSourceStack;
import io.papermc.paper.command.brigadier.Commands;
import io.papermc.paper.command.brigadier.argument.ArgumentTypes;
import io.papermc.paper.command.brigadier.argument.resolvers.selector.PlayerSelectorArgumentResolver;
import java.util.Collection;
import java.util.List;
import java.util.function.BiConsumer;
import java.util.function.Supplier;
import net.kyori.adventure.key.Key;
import org.bukkit.Location;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Player;

/** The /blades command. Paper checks the permission of each branch and hides what a player may not use. */
final class BladesCommand {
    private static final String ADMIN = "seasonblades.admin";
    private static final Key COMMAND = Key.key("seasonblades", "command");

    private final SeasonBlades plugin;

    BladesCommand(SeasonBlades plugin) {
        this.plugin = plugin;
    }

    LiteralCommandNode<CommandSourceStack> build() {
        return Commands.literal("blades")
                .requires(source -> source.getSender().hasPermission("seasonblades.use"))
                .then(Commands.literal("class")
                        .executes(player((game, player) -> game.menus().showClasses(player)))
                        .then(Commands.argument("season", StringArgumentType.word())
                                .suggests(options(() -> List.of(Season.values()).stream().map(Season::id).toList()))
                                .executes(this::chooseClass)))
                .then(Commands.literal("tree").executes(player((game, player) -> game.menus().showTree(player))))
                .then(Commands.literal("stats").executes(player(BladesCommand::stats)))
                .then(Commands.literal("cast")
                        .then(Commands.argument("skill", StringArgumentType.word())
                                .suggests(options(() -> plugin.game().config().classes().values().stream()
                                        .flatMap(type -> type.skills().stream()).map(SkillSpec::id).toList()))
                                .executes(this::cast)))
                .then(Commands.literal("spawn").requires(BladesCommand::isAdmin)
                        .then(Commands.argument("mob", StringArgumentType.word())
                                .suggests(options(() -> plugin.game().config().mobs().keySet()))
                                .executes(context -> spawn(context, 1))
                                .then(Commands.argument("count", IntegerArgumentType.integer(1, 20))
                                        .executes(context -> spawn(context, IntegerArgumentType.getInteger(context, "count"))))))
                .then(Commands.literal("xp").requires(BladesCommand::isAdmin)
                        .then(Commands.argument("players", ArgumentTypes.players())
                                .then(Commands.argument("amount", IntegerArgumentType.integer(1, 1_000_000))
                                        .executes(this::giveExperience))))
                .then(Commands.literal("reload").requires(BladesCommand::isAdmin).executes(this::reload))
                .build();
    }

    private static boolean isAdmin(CommandSourceStack source) {
        return source.getSender().hasPermission(ADMIN);
    }

    /** Runs for the player the command is about, which {@code /execute as} may have changed. */
    private Command<CommandSourceStack> player(BiConsumer<SeasonBlades.Game, Player> action) {
        return context -> {
            if (context.getSource().getExecutor() instanceof Player player) {
                action.accept(plugin.game(), player);
                return Command.SINGLE_SUCCESS;
            }
            plugin.game().messages().send(context.getSource().getSender(), "command.players-only");
            return 0;
        };
    }

    private static SuggestionProvider<CommandSourceStack> options(Supplier<Collection<String>> options) {
        return (context, builder) -> {
            options.get().stream().filter(option -> option.startsWith(builder.getRemainingLowerCase())).forEach(builder::suggest);
            return builder.buildFuture();
        };
    }

    private int chooseClass(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        String id = StringArgumentType.getString(context, "season");
        for (Season season : Season.values()) {
            if (season.id().equals(id)) {
                return player((game, player) -> game.menus().choose(player, season)).run(context);
            }
        }
        return unknown(context, id);
    }

    private int cast(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        String id = StringArgumentType.getString(context, "skill");
        SkillSpec skill = plugin.game().config().skill(id);
        return skill == null
                ? unknown(context, id)
                : player((game, player) -> game.caster().cast(player, skill)).run(context);
    }

    private int spawn(CommandContext<CommandSourceStack> context, int count) {
        String id = StringArgumentType.getString(context, "mob");
        SeasonBlades.Game game = plugin.game();
        MobSpec spec = game.config().mobs().get(id);
        if (spec == null) {
            return unknown(context, id);
        }
        Location center = context.getSource().getLocation();
        for (int i = 0; i < count; i++) {
            double angle = 2 * Math.PI * i / count;
            Location at = count == 1 ? center : center.clone().add(Math.cos(angle) * 2.5, 0, Math.sin(angle) * 2.5);
            game.mobs().spawn(spec, game.messages().shared("mob." + id), at);
        }
        game.messages().send(context.getSource().getSender(), "command.spawned",
                Messages.value("count", count), Messages.value("mob", game.messages().shared("mob." + id)));
        return count;
    }

    private int giveExperience(CommandContext<CommandSourceStack> context) throws CommandSyntaxException {
        List<Player> players = context.getArgument("players", PlayerSelectorArgumentResolver.class).resolve(context.getSource());
        int amount = IntegerArgumentType.getInteger(context, "amount");
        long given = players.stream().filter(player -> plugin.game().fighters().addExperience(player, amount, COMMAND)).count();
        plugin.game().messages().send(context.getSource().getSender(), "command.experience",
                Messages.value("amount", amount), Messages.value("count", given));
        return (int) given;
    }

    private static void stats(SeasonBlades.Game game, Player player) {
        Fighter fighter = game.fighters().of(player);
        if (fighter == null) {
            game.messages().send(player, "profile.loading");
            return;
        }
        int level = fighter.profile().level();
        game.messages().send(player, "command.stats",
                Messages.value("level", level),
                Messages.value("experience", fighter.profile().progress().experience()),
                Messages.value("next", game.config().levels().toNext(level)),
                Messages.value("mana", Math.round(fighter.maxMana())),
                Messages.value("points", game.config().tree().freePoints(level, fighter.profile().ranks())));
    }

    private int reload(CommandContext<CommandSourceStack> context) {
        CommandSender sender = context.getSource().getSender();
        String problems = plugin.reload();
        if (problems == null) {
            plugin.game().messages().send(sender, "command.reloaded");
            return Command.SINGLE_SUCCESS;
        }
        plugin.game().messages().send(sender, "command.reload-failed", Messages.value("problems", problems));
        return 0;
    }

    private int unknown(CommandContext<CommandSourceStack> context, String id) {
        plugin.game().messages().send(context.getSource().getSender(), "command.unknown", Messages.value("id", id));
        return 0;
    }
}
