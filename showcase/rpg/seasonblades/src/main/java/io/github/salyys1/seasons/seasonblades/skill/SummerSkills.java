package io.github.salyys1.seasons.seasonblades.skill;

import io.github.salyys1.seasons.common.Season;
import io.github.salyys1.seasons.common.fx.Particles;
import io.github.salyys1.seasons.common.fx.Pose;
import io.github.salyys1.seasons.common.fx.Shapes;
import io.github.salyys1.seasons.seasonblades.combat.Combat.Impact;
import java.util.ArrayList;
import java.util.List;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.entity.BlockDisplay;
import org.bukkit.entity.LivingEntity;
import org.bukkit.util.Vector;

/** Summer: control of the field. Push a group away, pull it together, then drop the sun on it. */
final class SummerSkills {
    private static final int WAVE_TICKS = 18;
    private static final int FLARE_WARNING = 16;

    private SummerSkills() {
    }

    static void tidalWave(Cast cast) {
        double width = cast.spec().radius() * 2;
        double length = cast.spec().range();
        int columns = (int) Math.ceil(width / 0.8);
        cast.sound(cast.origin(), Sound.AMBIENT_UNDERWATER_ENTER, 1.4, 0.8);
        cast.sound(cast.origin(), Sound.ITEM_TRIDENT_RIPTIDE_2, 0.8, 0.8);
        for (int i = 0; i < columns; i++) {
            double across = (i + 0.5) / columns * 2 - 1;
            // Highest in the middle, and the edges trail behind like a real wave front.
            double height = 3.4 - 1.6 * across * across + Cast.random(-0.15, 0.15);
            double lag = across * across * 1.4;
            Vector lane = cast.side().multiply(across * width / 2);
            water(cast, lane, lag, height, 0, Material.BLUE_STAINED_GLASS, length);
            water(cast, lane, lag + 0.6, height * 0.62, 0, Material.CYAN_STAINED_GLASS, length);
            water(cast, lane, lag - 0.25, 0.3, height, Material.WHITE_CONCRETE_POWDER, length);
        }
        List<LivingEntity> hit = new ArrayList<>();
        Vector push = cast.forward().clone().multiply(1.1).setY(0.4);
        cast.tasks().repeat(cast.origin(), 1, step -> {
            double front = 1 + (length - 1) * step / WAVE_TICKS;
            Location crest = cast.ahead(front).add(0, 1.6, 0);
            for (int i = -2; i <= 2; i++) {
                Location spray = crest.clone().add(cast.side().multiply(i * width / 5));
                Particles.burst(spray, Particle.SPLASH, 10, 0.5, 0.2);
                Particles.burst(spray, Particle.CLOUD, 1, 0.4, 0.02);
            }
            cast.strikeOnce(cast.ahead(front), cast.spec().radius() + 2, hit,
                    offset -> Shapes.inLane(offset, cast.forward(), front + 1, width), Impact.HEAVY, push);
            return step < WAVE_TICKS;
        });
    }

    private static void water(Cast cast, Vector lane, double lag, double height, double bottom, Material material, double length) {
        Pose from = wavePose(cast, lane, 1 - lag * 0.5, height * 0.3, bottom * 0.3, material);
        Pose to = wavePose(cast, lane, length - lag, height, bottom, material);
        BlockDisplay column = cast.stage().block(cast.origin(), material, from, WAVE_TICKS + 8);
        cast.stage().glide(column, 1, WAVE_TICKS, to);
        cast.stage().glide(column, WAVE_TICKS + 1, 6, wavePose(cast, lane, length + 1 - lag, 0.05, 0, material));
    }

    private static Pose wavePose(Cast cast, Vector lane, double distance, double height, double bottom, Material material) {
        Vector at = cast.forward().clone().multiply(distance).add(lane);
        double depth = material == Material.WHITE_CONCRETE_POWDER ? 0.55 : 0.75;
        return Pose.at(at.getX(), bottom + height / 2, at.getZ()).facing(cast.forward()).turned(14, 0, 0).scaled(0.8, height, depth);
    }

    static void sunFlare(Cast cast) {
        Location center = cast.aim();
        double radius = cast.spec().radius();
        cast.telegraphs().circle(center, radius, FLARE_WARNING, Material.YELLOW_CONCRETE, Color.fromARGB(90, 0xF2, 0xCC, 0x8F));
        cast.sound(center, Sound.BLOCK_BEACON_ACTIVATE, 1, 1.6);
        cast.tasks().later(center, FLARE_WARNING, () -> {
            beam(cast, center, Material.OCHRE_FROGLIGHT, radius * 0.45, 2);
            beam(cast, center, Material.YELLOW_STAINED_GLASS, radius * 0.85, 1);
            beam(cast, center, Material.ORANGE_STAINED_GLASS, radius * 1.25, 1);
            for (Vector offset : Shapes.ring(radius * 0.8, 14)) {
                Vector out = offset.clone().normalize();
                Pose flame = Pose.at(offset.getX(), 0.7, offset.getZ()).facing(out).turned(35, 0, 0).scaled(0.35, 1.8, 0.35);
                cast.stage().sprout(center, Material.SHROOMLIGHT, flame, 2, 5);
            }
            Particles.burst(center.clone().add(0, 1, 0), Particle.FLAME, 90, 0.6, 0.18);
            Particles.burst(center.clone().add(0, 0.4, 0), Particle.LAVA, 18, radius / 2, 0);
            Particles.burst(center.clone().add(0, 1, 0), Particle.EXPLOSION, 3, 1, 0);
            cast.sound(center, Sound.ITEM_FIRECHARGE_USE, 1.2, 0.6);
            cast.sound(center, Sound.ENTITY_GENERIC_EXPLODE, 0.8, 1.2);
            cast.strikeCircle(center, radius, Impact.HEAVY, 0.6, 0.55);
        });
    }

    private static void beam(Cast cast, Location center, Material material, double width, int rise) {
        double height = 16;
        Pose thin = Pose.at(0, height / 2, 0).scaled(0.05, height, 0.05);
        BlockDisplay beam = cast.stage().block(center, material, thin, 18);
        cast.stage().glide(beam, 1, rise, Pose.at(0, height / 2, 0).turned(0, 30, 0).scaled(width, height, width));
        cast.stage().glide(beam, 8, 8, Pose.at(0, height / 2, 0).turned(0, 80, 0).scaled(0.02, height, 0.02));
    }

    static void whirlpool(Cast cast) {
        Location center = cast.aim();
        double radius = cast.spec().radius();
        int duration = cast.spec().durationTicks();
        int arms = 5;
        int perArm = 9;
        List<BlockDisplay> shards = new ArrayList<>();
        for (int i = 0; i < arms * perArm; i++) {
            Material material = i % 3 == 0 ? Material.SEA_LANTERN : i % 3 == 1 ? Material.CYAN_STAINED_GLASS : Material.PRISMARINE;
            shards.add(cast.stage().block(center, material, whirlPose(i, arms, perArm, radius, 0).scaled(0.02), duration + 8));
        }
        cast.sound(center, Sound.BLOCK_BUBBLE_COLUMN_WHIRLPOOL_INSIDE, 1.6, 0.8);
        cast.tasks().repeat(center, 5, step -> {
            boolean ending = step * 5 >= duration;
            for (int i = 0; i < shards.size(); i++) {
                Pose next = whirlPose(i, arms, perArm, radius, step + 1);
                cast.stage().glide(shards.get(i), 1, 5, ending ? next.scaled(0.02) : next);
            }
            Particles.burst(center.clone().add(0, 0.5, 0), Particle.SPLASH, 40, radius / 2, 0.1);
            Particles.dust(center.clone().add(0, 0.8, 0), Season.SUMMER.primary(), 1.5f, 14, radius / 2.5);
            for (LivingEntity target : cast.combat().enemiesNear(cast.caster(), center, radius)) {
                Vector inward = center.toVector().subtract(target.getLocation().toVector());
                Vector pull = inward.lengthSquared() < 1 ? new Vector() : Shapes.flat(inward).multiply(0.42);
                if (step % 2 == 0) {
                    cast.strike(target, Impact.LIGHT, pull.setY(0.08));
                } else {
                    target.setVelocity(pull);
                }
            }
            return !ending;
        });
    }

    /** Five spiral arms that sink towards the middle. */
    private static Pose whirlPose(int index, int arms, int perArm, double radius, int step) {
        double along = (index / arms + 1.0) / perArm;
        double angle = 2 * Math.PI * (index % arms) / arms + along * 2.4 - step * 0.75;
        double distance = along * radius;
        return Pose.at(Math.cos(angle) * distance, 0.15 + along * along * 1.3, Math.sin(angle) * distance)
                .turned(0, -Math.toDegrees(angle), 20).scaled(0.35, 0.18, 0.5 + along);
    }
}
