package io.github.salyys1.seasons.seasonblades;

import io.github.salyys1.seasons.common.storage.PlayerSessions;
import io.github.salyys1.seasons.common.time.CooldownManager;
import io.github.salyys1.seasons.seasonblades.combat.ComboReader;
import io.github.salyys1.seasons.seasonblades.progress.PlayerProfile;
import io.github.salyys1.seasons.seasonblades.progress.SkillTree.Bonus;
import java.util.Map;

/** One online player in combat: the saved profile plus the state that a relog may reset. */
public final class Fighter extends PlayerSessions.Session {
    private final BladesConfig config;
    private final CooldownManager cooldowns = new CooldownManager(System::currentTimeMillis);
    private final ComboReader combo;
    private PlayerProfile profile;
    private Map<Bonus, Double> bonuses;
    private double mana;

    public Fighter(BladesConfig config, PlayerProfile profile) {
        this.config = config;
        this.combo = new ComboReader(config.comboWindowMillis(), System::currentTimeMillis);
        this.profile = profile;
        this.bonuses = config.tree().bonuses(profile.ranks());
        this.mana = getMaxMana();
    }

    public PlayerProfile getProfile() {
        return profile;
    }

    public void update(PlayerProfile changed) {
        profile = changed;
        bonuses = config.tree().bonuses(changed.ranks());
        markDirty();
    }

    public CooldownManager getCooldowns() {
        return cooldowns;
    }

    public ComboReader getCombo() {
        return combo;
    }

    public double getBonus(Bonus bonus) {
        return bonuses.getOrDefault(bonus, 0.0);
    }

    public double getMana() {
        return mana;
    }

    public double getMaxMana() {
        return config.mana().base() + config.mana().perLevel() * (profile.level() - 1) + getBonus(Bonus.MAX_MANA);
    }

    public void addMana(double amount) {
        mana = Math.clamp(mana + amount, 0, getMaxMana());
    }

    public void regenerate(double seconds) {
        addMana((config.mana().regenPerSecond() + getBonus(Bonus.MANA_REGEN)) * seconds);
    }

    public long cooldownMillis(long base) {
        return Math.round(base * (1 - Math.min(0.8, getBonus(Bonus.COOLDOWN))));
    }
}
