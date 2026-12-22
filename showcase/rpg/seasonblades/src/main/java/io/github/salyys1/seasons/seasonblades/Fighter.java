package io.github.salyys1.seasons.seasonblades;

import io.github.salyys1.seasons.common.storage.PlayerSessions;
import io.github.salyys1.seasons.common.time.Cooldowns;
import io.github.salyys1.seasons.seasonblades.combat.ComboReader;
import io.github.salyys1.seasons.seasonblades.progress.Profile;
import io.github.salyys1.seasons.seasonblades.progress.SkillTree.Bonus;
import java.util.Map;

/** One online player in combat: the saved profile plus the state that a relog may reset. */
public final class Fighter extends PlayerSessions.Session {
    private final BladesConfig config;
    private final Cooldowns cooldowns = new Cooldowns(System::currentTimeMillis);
    private final ComboReader combo;
    private Profile profile;
    private Map<Bonus, Double> bonuses;
    private double mana;

    public Fighter(BladesConfig config, Profile profile) {
        this.config = config;
        this.combo = new ComboReader(config.comboWindowMillis(), System::currentTimeMillis);
        this.profile = profile;
        this.bonuses = config.tree().bonuses(profile.ranks());
        this.mana = maxMana();
    }

    public Profile profile() {
        return profile;
    }

    public void update(Profile changed) {
        profile = changed;
        bonuses = config.tree().bonuses(changed.ranks());
        markDirty();
    }

    public Cooldowns cooldowns() {
        return cooldowns;
    }

    public ComboReader combo() {
        return combo;
    }

    public double bonus(Bonus bonus) {
        return bonuses.getOrDefault(bonus, 0.0);
    }

    public double mana() {
        return mana;
    }

    public double maxMana() {
        return config.mana().base() + config.mana().perLevel() * (profile.level() - 1) + bonus(Bonus.MAX_MANA);
    }

    public void addMana(double amount) {
        mana = Math.clamp(mana + amount, 0, maxMana());
    }

    public void regenerate(double seconds) {
        addMana((config.mana().regenPerSecond() + bonus(Bonus.MANA_REGEN)) * seconds);
    }

    public long cooldownMillis(long base) {
        return Math.round(base * (1 - Math.min(0.8, bonus(Bonus.COOLDOWN))));
    }
}
