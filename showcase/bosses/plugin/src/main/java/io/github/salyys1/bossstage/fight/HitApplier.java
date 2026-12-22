package io.github.salyys1.bossstage.fight;

import io.github.salyys1.bossstage.data.Effect;
import io.github.salyys1.bossstage.data.HitSpec;
import io.github.salyys1.bossstage.shape.Facing;
import io.github.salyys1.bossstage.shape.Shape;
import java.util.concurrent.ThreadLocalRandom;
import org.bukkit.Location;
import org.bukkit.NamespacedKey;
import org.bukkit.Particle;
import org.bukkit.Registry;
import org.bukkit.damage.DamageSource;
import org.bukkit.damage.DamageType;
import org.bukkit.entity.Mob;
import org.bukkit.entity.Player;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.util.Vector;

/** Makes a hit happen: damage, push and effect for everybody inside, particles and sound for everybody near. */
public final class HitApplier {
    private static final double HEIGHT = 4;
    private static final int LEAST_PARTICLES = 14;

    private final double damageFactor;

    HitApplier(double damageFactor) {
        this.damageFactor = damageFactor;
    }

    /** @return how many players were touched */
    int apply(Mob boss, HitSpec hit, Location center, Facing facing) {
        show(hit, center, facing);
        double reach = Shape.reach(hit) + 1;
        if (hit.shape() == Shape.SELF) {
            return 0;
        }
        int touched = 0;
        for (Player player : center.getNearbyPlayers(reach, HEIGHT, reach)) {
            Location at = player.getLocation();
            double dx = at.getX() - center.getX();
            double dz = at.getZ() - center.getZ();
            if (canHit(player) && Shape.touches(hit, facing.side(dx, dz), facing.ahead(dx, dz))) {
                strike(boss, hit, player, dx, dz, facing);
                touched++;
            }
        }
        return touched;
    }

    static boolean canHit(Player player) {
        return !player.isDead() && !player.getGameMode().isInvulnerable();
    }

    private void strike(Mob boss, HitSpec hit, Player player, double dx, double dz, Facing facing) {
        if (hit.damage() > 0) {
            player.setNoDamageTicks(0);
            player.damage(hit.damage() * damageFactor,
                    DamageSource.builder(DamageType.MOB_ATTACK).withCausingEntity(boss).withDirectEntity(boss).build());
        }
        player.setVelocity(push(hit, dx, dz, facing));
        switch (hit.effect()) {
            case SLOW -> player.addPotionEffect(new PotionEffect(PotionEffectType.SLOWNESS, 40, 1));
            case BLIND -> player.addPotionEffect(new PotionEffect(PotionEffectType.BLINDNESS, 50, 0));
            case BURN -> player.setFireTicks(Math.max(player.getFireTicks(), 60));
            case FREEZE -> {
                player.setFreezeTicks(Math.max(player.getFreezeTicks(), player.getMaxFreezeTicks() + 60));
                player.addPotionEffect(new PotionEffect(PotionEffectType.SLOWNESS, 60, 2));
            }
            case HEAL, NONE -> { }
        }
    }

    /** Lanes push along the lane, everything else away from its centre. A pull stops before it throws people across. */
    static Vector push(HitSpec hit, double dx, double dz, Facing facing) {
        double distance = Math.hypot(dx, dz);
        double strength = hit.push() < 0 ? -Math.min(-hit.push(), distance * 0.22) : hit.push();
        boolean along = hit.shape() == Shape.LANE || distance < 0.05;
        double x = along ? facing.forwardX() : dx / distance;
        double z = along ? facing.forwardZ() : dz / distance;
        return new Vector(x * strength, hit.lift(), z * strength);
    }

    private static void show(HitSpec hit, Location center, Facing facing) {
        if (!hit.sound().isEmpty()) {
            center.getWorld().playSound(center, hit.sound(), 2.5f, 1);
        }
        Particle particle = particle(hit.particle());
        if (particle == null) {
            return;
        }
        if (hit.shape() == Shape.SELF) {
            center.getWorld().spawnParticle(particle, center.clone().add(0, 2.5, 0), 24, 1.2, 1.2, 1.2, 0.02);
            return;
        }
        double reach = Shape.reach(hit);
        ThreadLocalRandom random = ThreadLocalRandom.current();
        int wanted = (int) Math.min(90, LEAST_PARTICLES + reach * reach * 0.9);
        for (int tries = 0, shown = 0; tries < wanted * 6 && shown < wanted; tries++) {
            double side = random.nextDouble(-reach, reach);
            double ahead = random.nextDouble(-reach, reach);
            if (Shape.contains(hit, side, ahead)) {
                shown++;
                center.getWorld().spawnParticle(particle, center.getX() + facing.worldX(side, ahead), center.getY() + 0.3,
                        center.getZ() + facing.worldZ(side, ahead), 1, 0.1, 0.15, 0.1, 0.02);
            }
        }
    }

    /** Particles that need extra data, such as a colour or a block, do not count: the boss files have no field for it. */
    private static Particle particle(String id) {
        NamespacedKey key = NamespacedKey.fromString(id);
        Particle particle = key == null ? null : Registry.PARTICLE_TYPE.get(key);
        return particle == null || particle.getDataType() != Void.class ? null : particle;
    }

    public static boolean particleWorks(String id) {
        return particle(id) != null;
    }

    /** Sounds outside the namespace of the game come from resource packs, which the server cannot check. */
    public static boolean soundExists(String id) {
        NamespacedKey key = NamespacedKey.fromString(id);
        return key != null && (!key.getNamespace().equals(NamespacedKey.MINECRAFT) || Registry.SOUND_EVENT.get(key) != null);
    }

    static boolean heals(HitSpec hit) {
        return hit.effect() == Effect.HEAL;
    }
}
