package io.github.salyys1.seasons.seasonblades.ui;

import io.github.salyys1.seasons.common.Season;
import io.github.salyys1.seasons.seasonblades.BladesConfig;
import io.github.salyys1.seasons.seasonblades.Fighter;
import io.github.salyys1.seasons.seasonblades.FighterManager;
import io.github.salyys1.seasons.seasonblades.WeaponFactory;
import io.github.salyys1.seasons.seasonblades.combat.ComboReader;
import io.github.salyys1.seasons.seasonblades.skill.SkillCaster;
import io.github.salyys1.seasons.seasonblades.skill.SkillSpec;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.TextComponent;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.entity.Player;

/**
 * The action bar: level, mana, and one entry per skill with its combo or its remaining cooldown.
 * While a combo is being typed the matching entries light up.
 */
public final class FightHud {
    /** Four times per second: fast enough for a countdown, and the client fades an action bar after two seconds. */
    public static final int PERIOD_TICKS = 5;

    private static final int CELLS = 24;
    private static final TextColor DIM = TextColor.color(0x7A7384);
    private static final TextColor EMPTY = TextColor.color(0x3B3542);
    private static final TextColor PAPER = TextColor.color(0xFFF8EC);

    private final BladesConfig config;
    private final FighterManager fighters;

    public FightHud(BladesConfig config, FighterManager fighters) {
        this.config = config;
        this.fighters = fighters;
    }

    /** Regenerates mana and redraws the bar when the player holds the weapon of their class. */
    public void tick(Player player) {
        Fighter fighter = fighters.getFighter(player);
        if (fighter == null) {
            return;
        }
        fighter.regenerate(PERIOD_TICKS / 20.0);
        Season season = fighter.getProfile().season();
        if (season != null && WeaponFactory.seasonOf(player.getInventory().getItemInMainHand()) == season) {
            player.sendActionBar(render(fighter, season));
        }
    }

    private Component render(Fighter fighter, Season season) {
        int filled = (int) Math.round(fighter.getMana() / fighter.getMaxMana() * CELLS);
        TextComponent.Builder bar = Component.text()
                .append(Component.text("Lv " + fighter.getProfile().level() + "  ", season.textColor()))
                .append(Component.text("|".repeat(filled), season.textColor()))
                .append(Component.text("|".repeat(CELLS - filled), EMPTY))
                .append(Component.text(" " + (int) fighter.getMana(), PAPER));
        String typed = fighter.getCombo().getTyped();
        for (SkillSpec skill : config.classes().get(season).skills()) {
            bar.append(Component.text("   ")).append(renderSkill(fighter, season, skill, typed));
        }
        return bar.build();
    }

    private static Component renderSkill(Fighter fighter, Season season, SkillSpec skill, String typed) {
        if (fighter.getProfile().level() < skill.unlockLevel()) {
            return Component.text("Lv " + skill.unlockLevel(), EMPTY);
        }
        long cooldown = fighter.getCooldowns().remainingMillis(skill.id());
        if (cooldown > 0) {
            return Component.text(SkillCaster.formatSeconds(cooldown) + "s", DIM);
        }
        if (fighter.getMana() < skill.mana()) {
            return Component.text(skill.combo(), NamedTextColor.DARK_RED);
        }
        int matched = skill.combo().startsWith(typed) ? typed.length() : 0;
        return Component.text("[", DIM)
                .append(Component.text(skill.combo().substring(0, matched), season.textColor()))
                .append(Component.text(skill.combo().substring(matched, ComboReader.LENGTH), PAPER))
                .append(Component.text("]", DIM));
    }
}
