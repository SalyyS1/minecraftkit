package io.github.salyys1.seasons.common.fx;

import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Particle;

/** Small particle helpers. Spread is the half-size of the box the particles start in. */
public final class ParticleEffects {
    private ParticleEffects() {
    }

    public static void spawnBurst(Location at, Particle particle, int count, double spread, double speed) {
        at.getWorld().spawnParticle(particle, at, count, spread, spread, spread, speed);
    }

    public static void spawnBurst(Location at, Particle particle, int count, double spread, double speed, Object data) {
        at.getWorld().spawnParticle(particle, at, count, spread, spread, spread, speed, data);
    }

    public static void spawnDust(Location at, Color color, float size, int count, double spread) {
        spawnBurst(at, Particle.DUST, count, spread, 0, new Particle.DustOptions(color, size));
    }
}
