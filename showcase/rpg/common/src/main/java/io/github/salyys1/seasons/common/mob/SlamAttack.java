package io.github.salyys1.seasons.common.mob;

import io.github.salyys1.seasons.common.fx.GroundWarnings;
import io.github.salyys1.seasons.common.fx.ParticleEffects;
import io.github.salyys1.seasons.common.fx.ShapeMath;
import io.github.salyys1.seasons.common.task.TaskScheduler;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Mob;
import org.bukkit.entity.Player;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.util.Vector;

/** A slow ground slam for big mobs: stop, show the circle, hit whoever is still inside. */
public final class SlamAttack {
    public static final Color DANGER = Color.fromARGB(95, 0xC8, 0x32, 0x28);
    private static final int WARNING = 26;
    private static final int PAUSE_SECONDS = 5;

    private final TaskScheduler tasks;
    private final GroundWarnings telegraphs;

    public SlamAttack(TaskScheduler tasks, GroundWarnings telegraphs) {
        this.tasks = tasks;
        this.telegraphs = telegraphs;
    }

    void attach(Mob mob, double radius, double damage) {
        int[] rest = {2};
        tasks.runTimer(mob, 20, step -> {
            LivingEntity target = mob.getTarget();
            boolean inReach = target != null && target.getWorld().equals(mob.getWorld())
                    && target.getLocation().distanceSquared(mob.getLocation()) < radius * radius;
            if (--rest[0] <= 0 && inReach) {
                rest[0] = PAUSE_SECONDS;
                slam(mob, radius, damage);
            }
            return !mob.isDead();
        });
    }

    private void slam(Mob mob, double radius, double damage) {
        Location center = mob.getLocation();
        mob.addPotionEffect(new PotionEffect(PotionEffectType.SLOWNESS, WARNING, 9, false, false));
        mob.getWorld().playSound(center, Sound.ENTITY_RAVAGER_ROAR, 0.8f, 1.3f);
        telegraphs.drawCircle(center, radius, WARNING, Material.RED_CONCRETE, DANGER);
        tasks.runLater(mob, WARNING, () -> hitPlayers(mob, center, radius, damage));
    }

    /** Shared with the arena boss: everyone still inside the marked circle is hit and thrown outwards. */
    public static void hitPlayers(LivingEntity attacker, Location center, double radius, double damage) {
        ParticleEffects.spawnBurst(center, Particle.DUST_PILLAR, 60, radius / 2.4, 0.1, Material.COARSE_DIRT.createBlockData());
        ParticleEffects.spawnBurst(center.clone().add(0, 0.5, 0), Particle.EXPLOSION, 2, radius / 4, 0);
        center.getWorld().playSound(center, Sound.ITEM_MACE_SMASH_GROUND_HEAVY, 1.2f, 0.8f);
        for (Player player : center.getNearbyPlayers(radius + 1)) {
            Vector offset = player.getLocation().toVector().subtract(center.toVector());
            if (ShapeMath.inCircle(offset, radius) && Math.abs(offset.getY()) < 3) {
                player.damage(damage, attacker);
                player.setVelocity(ShapeMath.flatten(offset).multiply(0.7).setY(0.45));
            }
        }
    }
}
