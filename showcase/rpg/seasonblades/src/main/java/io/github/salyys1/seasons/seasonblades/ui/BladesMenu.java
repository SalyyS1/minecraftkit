package io.github.salyys1.seasons.seasonblades.ui;

import io.github.salyys1.seasons.common.Season;
import io.github.salyys1.seasons.common.text.DialogHelper;
import io.github.salyys1.seasons.common.text.MessageManager;
import io.github.salyys1.seasons.seasonblades.BladesConfig;
import io.github.salyys1.seasons.seasonblades.Fighter;
import io.github.salyys1.seasons.seasonblades.FighterManager;
import io.github.salyys1.seasons.seasonblades.WeaponFactory;
import io.github.salyys1.seasons.seasonblades.progress.PlayerProfile;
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
public final class BladesMenu {
    private final BladesConfig config;
    private final FighterManager fighters;
    private final MessageManager messages;
    private final DialogHelper dialogs;

    public BladesMenu(BladesConfig config, FighterManager fighters, MessageManager messages, DialogHelper dialogs) {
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
            body.add(DialogBody.item(WeaponFactory.create(config.classes().get(season), player, messages))
                    .description(DialogBody.plainMessage(name.append(Component.newline()).append(description), 300))
                    .showDecorations(false).showTooltip(false).build());
            buttons.add(dialogs.createButton(name, description, 130, chooser -> chooseSeason(chooser, season)));
        }
        DialogHelper.show(player, messages.get(player, "menu.class.title"), body, buttons, 2, messages.get(player, "menu.close"));
    }

    public void chooseSeason(Player player, Season season) {
        if (fighters.getFighter(player) == null) {
            messages.send(player, "profile.loading");
            return;
        }
        fighters.chooseSeason(player, season);
        WeaponFactory.give(player, WeaponFactory.create(config.classes().get(season), player, messages));
        messages.send(player, "class.chosen", MessageManager.asTag("class", messages.get(player, "class." + season.id() + ".name")));
        config.classes().get(season).skills().forEach(skill -> messages.send(player, "class.skill-line",
                MessageManager.asTag("combo", skill.combo()),
                MessageManager.asTag("skill", messages.get(player, "skill." + skill.id() + ".name")),
                MessageManager.asTag("description", messages.get(player, "skill." + skill.id() + ".description")),
                MessageManager.asTag("level", skill.unlockLevel())));
        player.playSound(player, Sound.ITEM_ARMOR_EQUIP_NETHERITE, 1, 1.2f);
    }

    public void showTree(Player player) {
        Fighter fighter = fighters.getFighter(player);
        if (fighter == null) {
            messages.send(player, "profile.loading");
            return;
        }
        PlayerProfile profile = fighter.getProfile();
        List<ActionButton> buttons = new ArrayList<>();
        for (SkillTree.Node node : config.tree().nodes()) {
            buttons.add(dialogs.createButton(getLabel(player, node, profile), getTooltip(player, node), 160, buyer -> buy(buyer, node)));
        }
        Component points = messages.get(player, "menu.tree.points",
                MessageManager.asTag("points", config.tree().freePoints(profile.level(), profile.ranks())),
                MessageManager.asTag("level", profile.level()));
        DialogHelper.show(player, messages.get(player, "menu.tree.title"), List.of(DialogBody.plainMessage(points, 300)),
                buttons, 2, messages.get(player, "menu.close"));
    }

    private Component getLabel(Player player, SkillTree.Node node, PlayerProfile profile) {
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

    private Component getTooltip(Player player, SkillTree.Node node) {
        boolean share = node.bonus() != SkillTree.Bonus.MAX_MANA && node.bonus() != SkillTree.Bonus.MANA_REGEN;
        String amount = share ? Math.round(node.perRank() * 100) + "%" : String.format(Locale.ROOT, "%.1f", node.perRank());
        Component text = messages.get(player, "bonus." + node.bonus().name().toLowerCase(Locale.ROOT), MessageManager.asTag("amount", amount));
        if (node.requires().isEmpty()) {
            return text;
        }
        return text.append(Component.newline()).append(messages.get(player, "menu.tree.requires",
                MessageManager.asTag("node", messages.get(player, "tree." + node.requires())),
                MessageManager.asTag("rank", node.requiredRank())));
    }

    private void buy(Player player, SkillTree.Node node) {
        Fighter fighter = fighters.getFighter(player);
        if (fighter == null) {
            return;
        }
        // The dialog may be minutes old, so the rules are checked against the profile as it is now.
        PlayerProfile profile = fighter.getProfile();
        if (config.tree().check(node.id(), profile.level(), profile.ranks()) == SkillTree.Purchase.OK) {
            fighter.update(profile.withRank(node.id()));
            player.playSound(player, Sound.BLOCK_ENCHANTMENT_TABLE_USE, 0.8f, 1.4f);
        } else {
            player.playSound(player, Sound.BLOCK_NOTE_BLOCK_BASS, 0.6f, 0.7f);
        }
        showTree(player);
    }
}
