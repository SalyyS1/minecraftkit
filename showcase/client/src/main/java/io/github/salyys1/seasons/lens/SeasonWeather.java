package io.github.salyys1.seasons.lens;

import java.util.concurrent.ThreadLocalRandom;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.entity.Player;

/** Particles that only one player receives. */
final class SeasonWeather {

    private static final Color[] AUTUMN_LEAVES = {Color.fromRGB(0xD9662B), Color.fromRGB(0xF2B134), Color.fromRGB(0xB23A1E)};
    private static final int REACH = 14;

    private SeasonWeather() {
    }

    /** A few falling leaves or flakes around the viewer. */
    static void drift(Player viewer, Season season) {
        ThreadLocalRandom random = ThreadLocalRandom.current();
        Location eye = viewer.getEyeLocation();
        for (int i = 0; i < 6; i++) {
            Location spot = eye.clone().add(
                    random.nextDouble(-REACH, REACH), random.nextDouble(-1, 8), random.nextDouble(-REACH, REACH));
            emit(viewer, season, spot);
        }
    }

    /** One particle on the edge of the wipe. */
    static void spark(Player viewer, Season season, Location spot) {
        if (season == null) {
            viewer.spawnParticle(Particle.END_ROD, spot, 1, 0.2, 0.2, 0.2, 0.01);
        } else {
            emit(viewer, season, spot);
        }
    }

    private static void emit(Player viewer, Season season, Location spot) {
        switch (season) {
            case SPRING -> viewer.spawnParticle(Particle.CHERRY_LEAVES, spot, 1);
            case SUMMER -> viewer.spawnParticle(Particle.FIREFLY, spot, 1);
            case AUTUMN -> viewer.spawnParticle(Particle.TINTED_LEAVES, spot, 1,
                    AUTUMN_LEAVES[ThreadLocalRandom.current().nextInt(AUTUMN_LEAVES.length)]);
            case WINTER -> viewer.spawnParticle(Particle.SNOWFLAKE, spot, 1, 0.1, 0.1, 0.1, 0.01);
        }
    }
}
