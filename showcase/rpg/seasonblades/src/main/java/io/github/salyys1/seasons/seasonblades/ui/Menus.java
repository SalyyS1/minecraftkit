package io.github.salyys1.seasons.seasonblades.ui;

import io.github.salyys1.seasons.common.Season;
import io.github.salyys1.seasons.common.text.Dialogs;
import io.github.salyys1.seasons.common.text.Messages;
import io.github.salyys1.seasons.seasonblades.BladesConfig;
import io.github.salyys1.seasons.seasonblades.Fighter;
import io.github.salyys1.seasons.seasonblades.Fighters;
import io.github.salyys1.seasons.seasonblades.Weapons;
import io.github.salyys1.seasons.seasonblades.progress.Profile;
import io.github.salyys1.seasons.seasonblades.progress.SkillTree;
import io.papermc.paper.registry.data.dialog.ActionButton;
import io.papermc.paper.registry.data.dialog.body.DialogBody;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import org.bukkit.Sound;
import org.bukkit.entity.Player;

/** The class choice and the skill tree as native dialogs. */
public final class Menus {
    private final BladesConfig config;
    private final Fighters fighters;
    private final Messages messages;
    private final Dialogs dialogs;

    public Menus(BladesConfig config, Fighters fighters, Messages messages, Dialogs dialogs) {
        this.config = config;
        this.fighters = fighters;
        this.messages = messages;
        this.dialogs = dialogs;
    }

    public void showClasses(Player player) {
        List<DialogBody> body = new ArrayList<>();
        List<ActionButton> buttons = new ArrayList<>();
        for (Season season : Season.values()) {
            Component name = messages.get(player, "class." + season.id() + ".name");
            Component description = messages.get(player, "class." + season.id() + ".description");
            body.add(DialogBody.item(Weapons.create(config.classes().get(season), player, messages))
                    .description(DialogBody.plainMessage(name.append(Component.newline()).append(description), 300))
                    .showDecorations(false).showTooltip(false).build());
            buttons.add(dialogs.button(name, description, 130, chooser -> choose(chooser, season)));
        }
        Dialogs.show(player, messages.get(player, "menu.class.title"), body, buttons, 2, messages.get(player, "menu.close"));
    }

    public void choose(Player player, Season season) {
        if (fighters.of(player) == null) {
            messages.send(player, "profile.loading");
            return;
        }
        fighters.choose(player, season);
        Weapons.give(player, Weapons.create(config.classes().get(season), player, messages));
        messages.send(player, "class.chosen", Messages.value("class", messages.get(player, "class." + season.id() + ".name")));
        config.classes().get(season).skills().forEach(skill -> messages.send(player, "class.skill-line",
                Messages.value("combo", skill.combo()),
                Messages.value("skill", messages.get(player, "skill." + skill.id() + ".name")),
                Messages.value("description", messages.get(player, "skill." + skill.id() + ".description")),
                Messages.value("level", skill.unlockLevel())));
        player.playSound(player, Sound.ITEM_ARMOR_EQUIP_NETHERITE, 1, 1.2f);
    }

    public void showTree(Player player) {
        Fighter fighter = fighters.of(player);
        if (fighter == null) {
            messages.send(player, "profile.loading");
            return;
        }
        Profile profile = fighter.profile();
        List<ActionButton> buttons = new ArrayList<>();
        for (SkillTree.Node node : config.tree().nodes()) {
            buttons.add(dialogs.button(label(player, node, profile), tooltip(player, node), 160, buyer -> buy(buyer, node)));
        }
        Component points = messages.get(player, "menu.tree.points",
                Messages.value("points", config.tree().freePoints(profile.level(), profile.ranks())),
                Messages.value("level", profile.level()));
        Dialogs.show(player, messages.get(player, "menu.tree.title"), List.of(DialogBody.plainMessage(points, 300)),
                buttons, 2, messages.get(player, "menu.close"));
    }

    private Component label(Player player, SkillTree.Node node, Profile profile) {
        Map<String, Integer> ranks = profile.ranks();
        NamedTextColor color = switch (config.tree().check(node.id(), profile.level(), ranks)) {
            case OK -> NamedTextColor.GREEN;
            case MAXED -> NamedTextColor.GOLD;
            case NO_POINTS -> NamedTextColor.WHITE;
            case LOCKED -> NamedTextColor.DARK_GRAY;
        };
        return messages.get(player, "tree." + node.id())
                .append(Component.text(" " + ranks.getOrDefault(node.id(), 0) + "/" + node.maxRank())).color(color);
    }

    private Component tooltip(Player player, SkillTree.Node node) {
        boolean share = node.bonus() != SkillTree.Bonus.MAX_MANA && node.bonus() != SkillTree.Bonus.MANA_REGEN;
        String amount = share ? Math.round(node.perRank() * 100) + "%" : String.format(Locale.ROOT, "%.1f", node.perRank());
        Component text = messages.get(player, "bonus." + node.bonus().name().toLowerCase(Locale.ROOT), Messages.value("amount", amount));
        if (node.requires().isEmpty()) {
            return text;
        }
        return text.append(Component.newline()).append(messages.get(player, "menu.tree.requires",
                Messages.value("node", messages.get(player, "tree." + node.requires())),
                Messages.value("rank", node.requiredRank())));
    }

    private void buy(Player player, SkillTree.Node node) {
        Fighter fighter = fighters.of(player);
        if (fighter == null) {
            return;
        }
        // The dialog may be minutes old, so the rules are checked against the profile as it is now.
        Profile profile = fighter.profile();
        if (config.tree().check(node.id(), profile.level(), profile.ranks()) == SkillTree.Purchase.OK) {
            fighter.update(profile.withRank(node.id()));
            player.playSound(player, Sound.BLOCK_ENCHANTMENT_TABLE_USE, 0.8f, 1.4f);
        } else {
            player.playSound(player, Sound.BLOCK_NOTE_BLOCK_BASS, 0.6f, 0.7f);
        }
        showTree(player);
    }
}
