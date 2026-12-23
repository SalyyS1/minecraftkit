package io.github.salyys1.seasons.seasonblades;

import io.github.salyys1.seasons.common.Season;
import io.github.salyys1.seasons.common.storage.PlayerSessions;
import io.github.salyys1.seasons.common.text.MessageManager;
import io.github.salyys1.seasons.seasonblades.api.BladeLevelUpEvent;
import io.github.salyys1.seasons.seasonblades.api.SeasonBladesApi;
import io.github.salyys1.seasons.seasonblades.progress.LevelCurve;
import io.github.salyys1.seasons.seasonblades.progress.PlayerProfile;
import net.kyori.adventure.key.Key;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.entity.Player;

/** Changes the profiles of online players: class, experience and levels. Also the public service of the plugin. */
public final class FighterManager implements SeasonBladesApi {
    private final BladesConfig config;
    private final MessageManager messages;
    private final PlayerSessions<Fighter> sessions;

    public FighterManager(BladesConfig config, MessageManager messages, PlayerSessions<Fighter> sessions) {
        this.config = config;
        this.messages = messages;
        this.sessions = sessions;
    }

    /** The fighter, or null while the profile is not available. */
    public Fighter getFighter(Player player) {
        return sessions.getSession(player);
    }

    public void chooseSeason(Player player, Season season) {
        Fighter fighter = getFighter(player);
        if (fighter != null) {
            fighter.update(fighter.getProfile().withSeason(season));
        }
    }

    @Override
    public int level(Player player) {
        Fighter fighter = getFighter(player);
        return fighter == null ? 0 : fighter.getProfile().level();
    }

    @Override
    public boolean addExperience(Player player, int amount, Key source) {
        Fighter fighter = getFighter(player);
        if (fighter == null || amount <= 0) {
            return false;
        }
        PlayerProfile before = fighter.getProfile();
        LevelCurve.Progress after = config.levels().add(before.progress(), amount);
        fighter.update(before.withProgress(after));
        if (after.level() > before.level()) {
            celebrate(player, fighter);
            new BladeLevelUpEvent(player, before.level(), after.level()).callEvent();
        }
        return true;
    }

    private void celebrate(Player player, Fighter fighter) {
        fighter.addMana(fighter.getMaxMana());
        messages.send(player, "level.up", MessageManager.asTag("level", fighter.getProfile().level()),
                MessageManager.asTag("points", config.tree().freePoints(fighter.getProfile().level(), fighter.getProfile().ranks())));
        player.getWorld().playSound(player, Sound.ENTITY_PLAYER_LEVELUP, 0.8f, 1.2f);
        player.getWorld().spawnParticle(Particle.TOTEM_OF_UNDYING, player.getLocation().add(0, 0.2, 0), 30, 0.7, 0.1, 0.7, 0.2);
    }
}
