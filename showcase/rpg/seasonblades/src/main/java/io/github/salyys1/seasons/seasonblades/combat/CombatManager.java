package io.github.salyys1.seasons.seasonblades.combat;

import io.github.salyys1.seasons.common.PluginKeys;
import io.github.salyys1.seasons.common.fx.DisplayPose;
import io.github.salyys1.seasons.common.fx.DisplaySpawner;
import io.github.salyys1.seasons.common.fx.ParticleEffects;
import io.github.salyys1.seasons.common.mob.HealthBar;
import io.github.salyys1.seasons.common.task.TaskScheduler;
import io.github.salyys1.seasons.seasonblades.BladesConfig;
import io.github.salyys1.seasons.seasonblades.Fighter;
import io.github.salyys1.seasons.seasonblades.progress.SkillTree.Bonus;
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.damage.DamageSource;
import org.bukkit.damage.DamageType;
import org.bukkit.entity.Enemy;
import org.bukkit.entity.Entity;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;
import org.bukkit.entity.TextDisplay;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.util.Vector;

/** Applies hits: asks {@link DamageFormula} for the number, then makes the hit visible, audible and heavy. */
public final class CombatManager {
    /** How hard a hit feels. It never changes the damage. */
    public enum Impact { LIGHT, HEAVY }

    private static final TextColor NORMAL = TextColor.color(0xFFF8EC);
    private static final TextColor CRITICAL = TextColor.color(0xF2B134);
    private static final TextColor HEALING = TextColor.color(0x7FB069);

    private final BladesConfig config;
    private final DisplaySpawner stage;
    private final TaskScheduler tasks;

    public CombatManager(BladesConfig config, DisplaySpawner stage, TaskScheduler tasks) {
        this.config = config;
        this.stage = stage;
        this.tasks = tasks;
    }

    /** Skills hit monsters, and other players only when the config allows it. Pets, villagers and NPCs are safe. */
    public boolean canHit(Player attacker, Entity target) {
        if (!(target instanceof LivingEntity living) || living.isDead() || target.equals(attacker)) {
            return false;
        }
        if (target instanceof Player other) {
            return config.pvp() && !other.getGameMode().isInvulnerable();
        }
        return target instanceof Enemy;
    }

    public List<LivingEntity> enemiesNear(Player attacker, Location center, double radius) {
        return center.getNearbyLivingEntities(radius, 4).stream().filter(target -> canHit(attacker, target)).toList();
    }

    /**
     * Skill damage. It uses the MAGIC damage type because that one skips vanilla armour: the formula is then the only
     * thing that decides the number, and the melee listener does not see the hit as a sword swing.
     *
     * @param push velocity the target gets when the hit lands, or a zero vector
     */
    public void strike(Player attacker, Fighter fighter, LivingEntity target, double power, Impact impact, Vector push) {
        boolean critical = rollCritical(fighter);
        double amount = getDamage(fighter, target, power, critical);
        target.setNoDamageTicks(0);
        target.damage(amount, DamageSource.builder(DamageType.MAGIC)
                .withCausingEntity(attacker).withDirectEntity(attacker).build());
        showHit(target, amount, critical, impact);
        push(target, impact, push);
    }

    public boolean rollCritical(Fighter fighter) {
        double chance = config.criticalChance() + fighter.getBonus(Bonus.CRITICAL_CHANCE);
        return ThreadLocalRandom.current().nextDouble() < chance;
    }

    public double getDamage(Fighter fighter, LivingEntity target, double power, boolean critical) {
        double defense = target.getPersistentDataContainer().getOrDefault(PluginKeys.DEFENSE, PersistentDataType.DOUBLE, 0.0);
        return config.formula().damage(power, fighter.getProfile().level(), fighter.getBonus(Bonus.POWER), critical, defense);
    }

    public void heal(Fighter fighter, LivingEntity target, double power) {
        double missing = HealthBar.maxHealth(target) - target.getHealth();
        double amount = config.formula().healing(power, fighter.getProfile().level(), fighter.getBonus(Bonus.POWER));
        if (missing < 0.05) {
            return;
        }
        target.heal(amount);
        showNumber(target, Component.text("+" + Math.round(Math.min(missing, amount)), HEALING), 0.9);
        ParticleEffects.spawnBurst(target.getLocation().add(0, 1.2, 0), Particle.HEART, 2, 0.4, 0);
    }

    public void showHit(LivingEntity target, double amount, boolean critical, Impact impact) {
        Location chest = target.getLocation().add(0, target.getHeight() * 0.6, 0);
        boolean heavy = impact == Impact.HEAVY;
        showNumber(target, Component.text((critical ? "✦" : "") + Math.max(1, Math.round(amount)), critical ? CRITICAL : NORMAL),
                critical || heavy ? 1.5 : 1.0);
        ParticleEffects.spawnBurst(chest, critical ? Particle.ENCHANTED_HIT : Particle.CRIT, heavy ? 16 : 7, 0.25, 0.35);
        target.getWorld().playSound(chest, critical ? Sound.ENTITY_PLAYER_ATTACK_CRIT : Sound.ENTITY_PLAYER_ATTACK_STRONG,
                0.8f, heavy ? 0.75f : 1.15f);
        if (heavy) {
            ParticleEffects.spawnBurst(chest, Particle.SWEEP_ATTACK, 1, 0, 0);
            target.getWorld().playSound(chest, Sound.ITEM_MACE_SMASH_GROUND, 0.5f, 1.2f);
        }
    }

    /**
     * Hitstop: a heavy hit pins the target in place for a moment and only then throws it. The pause is what sells the
     * weight. Nothing is frozen by a flag, so an interrupted hitstop cannot leave a mob stuck.
     */
    private void push(LivingEntity target, Impact impact, Vector push) {
        int pause = impact == Impact.HEAVY ? config.hitstopTicks() : 0;
        tasks.runTimer(target, 1, step -> {
            if (step < pause) {
                target.setVelocity(new Vector());
                return true;
            }
            target.setVelocity(push);
            return false;
        });
    }

    private void showNumber(LivingEntity target, Component text, double size) {
        ThreadLocalRandom random = ThreadLocalRandom.current();
        double x = random.nextDouble(-0.6, 0.6);
        double z = random.nextDouble(-0.6, 0.6);
        Location at = target.getLocation().add(x, target.getHeight() * 0.8, z);
        TextDisplay number = stage.spawnText(at, text, DisplayPose.at(0, 0, 0).scaled(size * 0.4), 18);
        number.setShadowed(true);
        number.setSeeThrough(true);
        stage.moveTo(number, 1, 4, DisplayPose.at(0, 0.7, 0).scaled(size * 1.25));
        stage.moveTo(number, 9, 8, DisplayPose.at(0, 1.5, 0).scaled(size * 0.3));
    }
}
