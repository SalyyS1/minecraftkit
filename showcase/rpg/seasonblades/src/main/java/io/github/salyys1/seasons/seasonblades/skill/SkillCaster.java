package io.github.salyys1.seasons.seasonblades.skill;

import io.github.salyys1.seasons.common.Season;
import io.github.salyys1.seasons.common.fx.DisplaySpawner;
import io.github.salyys1.seasons.common.fx.GroundWarnings;
import io.github.salyys1.seasons.common.fx.SlashEffects;
import io.github.salyys1.seasons.common.task.TaskScheduler;
import io.github.salyys1.seasons.common.text.MessageManager;
import io.github.salyys1.seasons.seasonblades.BladesConfig;
import io.github.salyys1.seasons.seasonblades.Fighter;
import io.github.salyys1.seasons.seasonblades.FighterManager;
import io.github.salyys1.seasons.seasonblades.WeaponFactory;
import io.github.salyys1.seasons.seasonblades.combat.CombatManager;
import io.github.salyys1.seasons.seasonblades.combat.ComboReader;
import java.util.Locale;
import java.util.Map;
import org.bukkit.GameMode;
import org.bukkit.Sound;
import org.bukkit.entity.Player;

/** Decides whether a skill may start, pays for it, and starts it. */
public final class SkillCaster {
    /** Behaviour by the id used in classes.yml. */
    public static final Map<String, Skill> SKILLS = Map.ofEntries(
            Map.entry("petal_dash", SpringSkills::petalDash),
            Map.entry("bloom_circle", SpringSkills::bloomCircle),
            Map.entry("thorn_whip", SpringSkills::thornWhip),
            Map.entry("tidal_wave", SummerSkills::tidalWave),
            Map.entry("sun_flare", SummerSkills::sunFlare),
            Map.entry("whirlpool", SummerSkills::showWhirlpool),
            Map.entry("leaf_cyclone", AutumnSkills::leafCyclone),
            Map.entry("harvest_cleave", AutumnSkills::harvestCleave),
            Map.entry("molten_slam", AutumnSkills::moltenSlam),
            Map.entry("frost_lance", WinterSkills::frostLance),
            Map.entry("ice_wall", WinterSkills::iceWall),
            Map.entry("blizzard", WinterSkills::showBlizzard));

    private final BladesConfig config;
    private final FighterManager fighters;
    private final MessageManager messages;
    private final CombatManager combat;
    private final TaskScheduler tasks;
    private final DisplaySpawner stage;
    private final SlashEffects slashes;
    private final GroundWarnings telegraphs;

    public SkillCaster(
            BladesConfig config, FighterManager fighters, MessageManager messages, CombatManager combat, TaskScheduler tasks, DisplaySpawner stage,
            SlashEffects slashes, GroundWarnings telegraphs) {
        this.config = config;
        this.fighters = fighters;
        this.messages = messages;
        this.combat = combat;
        this.tasks = tasks;
        this.stage = stage;
        this.slashes = slashes;
        this.telegraphs = telegraphs;
    }

    /** One click with a season weapon; {@code touched} as in {@link ComboReader#click}. The third one of a combo casts. */
    public void click(Player player, char button, boolean touched) {
        Fighter fighter = fighters.getFighter(player);
        if (fighter == null || fighter.getProfile().season() == null) {
            return;
        }
        BladesConfig.BladeClass type = config.classes().get(fighter.getProfile().season());
        String finished = fighter.getCombo().click(button, touched, type.combos());
        if (!finished.isEmpty()) {
            cast(player, type.byCombo(finished));
        } else if (!fighter.getCombo().getTyped().isEmpty()) {
            player.playSound(player, Sound.BLOCK_NOTE_BLOCK_HAT, 0.5f, 1.2f + 0.3f * fighter.getCombo().getTyped().length());
        }
    }

    /** Casts a skill of the player's own class, or tells the player why not. */
    public boolean cast(Player player, SkillSpec spec) {
        Fighter fighter = fighters.getFighter(player);
        String refusal = getRefusal(player, fighter, spec);
        if (refusal != null) {
            messages.send(player, refusal,
                    MessageManager.asTag("skill", messages.get(player, "skill." + spec.id() + ".name")),
                    MessageManager.asTag("level", spec.unlockLevel()),
                    MessageManager.asTag("mana", Math.round(spec.mana())),
                    MessageManager.asTag("seconds", fighter == null ? "" : formatSeconds(fighter.getCooldowns().remainingMillis(spec.id()))));
            player.playSound(player, Sound.BLOCK_NOTE_BLOCK_BASS, 0.6f, 0.7f);
            return false;
        }
        fighter.getCooldowns().tryStart(spec.id(), fighter.cooldownMillis(spec.cooldownMillis()));
        fighter.addMana(-spec.mana());
        SKILLS.get(spec.id()).cast(SkillCast.of(player, fighter, spec, combat, tasks, stage, slashes, telegraphs));
        return true;
    }

    /** The message key that explains why the skill cannot start, or null when it can. */
    private String getRefusal(Player player, Fighter fighter, SkillSpec spec) {
        if (fighter == null) {
            return "profile.loading";
        }
        Season season = fighter.getProfile().season();
        boolean ownClass = season != null && config.classes().get(season).skills().contains(spec);
        if (!ownClass || WeaponFactory.seasonOf(player.getInventory().getItemInMainHand()) != season) {
            return "cast.wrong-weapon";
        }
        if (player.isDead() || player.getGameMode() == GameMode.SPECTATOR) {
            return "cast.not-now";
        }
        if (fighter.getProfile().level() < spec.unlockLevel()) {
            return "cast.locked";
        }
        if (!fighter.getCooldowns().isReady(spec.id())) {
            return "cast.cooldown";
        }
        return fighter.getMana() < spec.mana() ? "cast.mana" : null;
    }

    /** One decimal, rounded up, so the display never says 0.0 while the skill is still blocked. */
    public static String formatSeconds(long millis) {
        return String.format(Locale.ROOT, "%.1f", Math.ceil(millis / 100.0) / 10);
    }
}
