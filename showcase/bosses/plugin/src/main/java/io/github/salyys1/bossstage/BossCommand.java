package io.github.salyys1.bossstage;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.arguments.StringArgumentType;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.brigadier.suggestion.SuggestionProvider;
import com.mojang.brigadier.tree.LiteralCommandNode;
import io.github.salyys1.bossstage.data.BossSpec;
import io.github.salyys1.bossstage.data.SkillSpec;
import io.github.salyys1.bossstage.fight.BossFight;
import io.github.salyys1.bossstage.npc.NpcActor;
import io.papermc.paper.command.brigadier.CommandSourceStack;
import io.papermc.paper.command.brigadier.Commands;
import java.io.IOException;
import java.util.Collection;
import java.util.List;
import java.util.function.Function;
import java.util.function.Supplier;
import java.util.logging.Level;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import org.bukkit.Location;

/** The /boss command. Everything happens where the command runs, so "execute positioned" works from the console. */
final class BossCommand {
    private static final double SAME_BOSS = 24;

    private final BossStage plugin;

    BossCommand(BossStage plugin) {
        this.plugin = plugin;
    }

    LiteralCommandNode<CommandSourceStack> build() {
        return Commands.literal("boss")
                .requires(source -> source.getSender().hasPermission("bossstage.admin"))
                .then(Commands.literal("list").executes(this::list))
                .then(Commands.literal("stop").executes(this::stop))
                .then(Commands.literal("reload").executes(this::reload))
                .then(Commands.literal("spawn")
                        .then(word("id", context -> plugin.bosses().keySet()).executes(this::spawn)))
                .then(Commands.literal("skill")
                        .then(word("id", context -> plugin.bosses().keySet())
                                .then(word("skill", this::skillsOf).executes(this::skill))))
                .then(Commands.literal("npc")
                        .then(word("model", context -> plugin.characterModels()).executes(this::npc)
                                .then(word("clip", context -> plugin.clipsOf(StringArgumentType.getString(context, "model"))).executes(this::npcClip))))
                .build();
    }

    private static com.mojang.brigadier.builder.RequiredArgumentBuilder<CommandSourceStack, String> word(String name,
            Function<CommandContext<CommandSourceStack>, Collection<String>> options) {
        SuggestionProvider<CommandSourceStack> suggestions = (context, builder) -> {
            options.apply(context).stream().filter(option -> option.startsWith(builder.getRemainingLowerCase())).forEach(builder::suggest);
            return builder.buildFuture();
        };
        return Commands.argument(name, StringArgumentType.word()).suggests(suggestions);
    }

    private Collection<String> skillsOf(CommandContext<CommandSourceStack> context) {
        BossSpec spec = plugin.bosses().get(StringArgumentType.getString(context, "id"));
        return spec == null ? List.of() : spec.skills().stream().map(SkillSpec::id).toList();
    }

    private int list(CommandContext<CommandSourceStack> context) {
        String language = plugin.rules().language();
        plugin.bosses().values().forEach(spec -> say(context, NamedTextColor.GOLD,
                spec.id() + ": " + spec.name().in(language) + ", " + (int) spec.health() + " HP, " + spec.skills().size() + " skills"));
        plugin.stage().bosses().forEach(fight -> say(context, NamedTextColor.GREEN, "On stage: " + fight.spec().id()
                + " at " + place(fight.location()) + ", " + Math.round(fight.health()) + " HP, phase " + fight.phase()));
        plugin.stage().characters().forEach(actor -> say(context, NamedTextColor.GREEN,
                "On stage: " + actor.model() + " at " + place(actor.location())));
        return Command.SINGLE_SUCCESS;
    }

    private int stop(CommandContext<CommandSourceStack> context) {
        say(context, NamedTextColor.GREEN, plugin.stage().clear() + " removed.");
        return Command.SINGLE_SUCCESS;
    }

    private int reload(CommandContext<CommandSourceStack> context) {
        try {
            plugin.reload(() -> say(context, NamedTextColor.GREEN, plugin.bosses().size() + " bosses read. Players may need the new resource pack."));
        } catch (IOException | RuntimeException failed) {
            plugin.getLogger().log(Level.WARNING, "Reload failed", failed);
            return fail(context, failed.getMessage());
        }
        return Command.SINGLE_SUCCESS;
    }

    private int spawn(CommandContext<CommandSourceStack> context) {
        BossSpec spec = plugin.bosses().get(StringArgumentType.getString(context, "id"));
        if (spec == null) {
            return fail(context, "No such boss. Try /boss list.");
        }
        return guarded(context, () -> {
            plugin.stage().add(new BossFight(spec, plugin.rules(), context.getSource().getLocation(), false));
            return spec.name().in(plugin.rules().language()) + " enters.";
        });
    }

    /** Plays a skill on a boss that is already here, or on a harmless copy that leaves afterwards. */
    private int skill(CommandContext<CommandSourceStack> context) {
        BossSpec spec = plugin.bosses().get(StringArgumentType.getString(context, "id"));
        SkillSpec skill = spec == null ? null : spec.skill(StringArgumentType.getString(context, "skill")).orElse(null);
        if (skill == null) {
            return fail(context, "No such boss or skill.");
        }
        Location here = context.getSource().getLocation();
        return guarded(context, () -> {
            BossFight fight = plugin.stage().bosses().stream()
                    .filter(one -> one.spec().id().equals(spec.id()) && one.location().getWorld().equals(here.getWorld()))
                    .filter(one -> one.location().distance(here) < SAME_BOSS).findFirst().orElse(null);
            if (fight == null) {
                fight = new BossFight(spec, plugin.rules(), here, true);
                plugin.stage().add(fight);
            }
            if (!fight.start(skill)) {
                throw new IllegalStateException("The boss is busy with its entrance, its second phase or its death.");
            }
            return skill.name().in(plugin.rules().language());
        });
    }

    private int npc(CommandContext<CommandSourceStack> context) {
        String model = StringArgumentType.getString(context, "model");
        return guarded(context, () -> {
            plugin.stage().add(new NpcActor(model, context.getSource().getLocation(),
                    plugin.getConfig().getDouble("npc.greet-distance", 5), plugin.getConfig().getDouble("npc.greet-pause", 15),
                    job -> plugin.getConfig().getString("npc.clips." + model + "." + job)));
            return model + " is at work.";
        });
    }

    private int npcClip(CommandContext<CommandSourceStack> context) {
        String model = StringArgumentType.getString(context, "model");
        String clip = StringArgumentType.getString(context, "clip");
        boolean played = false;
        for (NpcActor actor : plugin.stage().characters()) {
            played |= actor.model().equals(model) && actor.play(clip);
        }
        return played ? Command.SINGLE_SUCCESS : fail(context, "No " + model + " on stage with a clip " + clip + ".");
    }

    private int guarded(CommandContext<CommandSourceStack> context, Supplier<String> action) {
        try {
            say(context, NamedTextColor.GREEN, action.get());
            return Command.SINGLE_SUCCESS;
        } catch (IllegalStateException refused) {
            return fail(context, refused.getMessage());
        }
    }

    private static String place(Location at) {
        return at.getBlockX() + " " + at.getBlockY() + " " + at.getBlockZ();
    }

    private static int fail(CommandContext<CommandSourceStack> context, String why) {
        say(context, NamedTextColor.RED, why);
        return 0;
    }

    private static void say(CommandContext<CommandSourceStack> context, NamedTextColor color, String text) {
        context.getSource().getSender().sendMessage(Component.text(text, color));
    }
}
