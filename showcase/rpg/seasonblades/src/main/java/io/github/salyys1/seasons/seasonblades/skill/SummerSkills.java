package io.github.salyys1.seasons.seasonblades.skill;

import io.github.salyys1.seasons.common.Season;
import io.github.salyys1.seasons.common.fx.DisplayPose;
import io.github.salyys1.seasons.common.fx.ParticleEffects;
import io.github.salyys1.seasons.common.fx.ShapeMath;
import io.github.salyys1.seasons.seasonblades.combat.CombatManager.Impact;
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

    static void tidalWave(SkillCast cast) {
        double width = cast.spec().radius() * 2;
        double length = cast.spec().range();
        int columns = (int) Math.ceil(width / 0.8);
        cast.playSound(cast.origin(), Sound.AMBIENT_UNDERWATER_ENTER, 1.4, 0.8);
        cast.playSound(cast.origin(), Sound.ITEM_TRIDENT_RIPTIDE_2, 0.8, 0.8);
        for (int i = 0; i < columns; i++) {
            double across = (i + 0.5) / columns * 2 - 1;
            // Highest in the middle, and the edges trail behind like a real wave front.
            double height = 3.4 - 1.6 * across * across + SkillCast.randomBetween(-0.15, 0.15);
            double lag = across * across * 1.4;
            Vector lane = cast.getSide().multiply(across * width / 2);
            spawnWater(cast, lane, lag, height, 0, Material.BLUE_STAINED_GLASS, length);
            spawnWater(cast, lane, lag + 0.6, height * 0.62, 0, Material.CYAN_STAINED_GLASS, length);
            spawnWater(cast, lane, lag - 0.25, 0.3, height, Material.WHITE_CONCRETE_POWDER, length);
        }
        List<LivingEntity> hit = new ArrayList<>();
        Vector push = cast.forward().clone().multiply(1.1).setY(0.4);
        cast.tasks().runTimer(cast.origin(), 1, step -> {
            double front = 1 + (length - 1) * step / WAVE_TICKS;
            Location crest = cast.getAhead(front).add(0, 1.6, 0);
            for (int i = -2; i <= 2; i++) {
                Location spray = crest.clone().add(cast.getSide().multiply(i * width / 5));
                ParticleEffects.spawnBurst(spray, Particle.SPLASH, 10, 0.5, 0.2);
                ParticleEffects.spawnBurst(spray, Particle.CLOUD, 1, 0.4, 0.02);
            }
            cast.strikeOnce(cast.getAhead(front), cast.spec().radius() + 2, hit,
                    offset -> ShapeMath.inLane(offset, cast.forward(), front + 1, width), Impact.HEAVY, push);
            return step < WAVE_TICKS;
        });
    }

    private static void spawnWater(SkillCast cast, Vector lane, double lag, double height, double bottom, Material material, double length) {
        DisplayPose from = wavePose(cast, lane, 1 - lag * 0.5, height * 0.3, bottom * 0.3, material);
        DisplayPose to = wavePose(cast, lane, length - lag, height, bottom, material);
        BlockDisplay column = cast.stage().spawnBlock(cast.origin(), material, from, WAVE_TICKS + 8);
        cast.stage().moveTo(column, 1, WAVE_TICKS, to);
        cast.stage().moveTo(column, WAVE_TICKS + 1, 6, wavePose(cast, lane, length + 1 - lag, 0.05, 0, material));
    }

    private static DisplayPose wavePose(SkillCast cast, Vector lane, double distance, double height, double bottom, Material material) {
        Vector at = cast.forward().clone().multiply(distance).add(lane);
        double depth = material == Material.WHITE_CONCRETE_POWDER ? 0.55 : 0.75;
        return DisplayPose.at(at.getX(), bottom + height / 2, at.getZ()).facing(cast.forward()).turned(14, 0, 0).scaled(0.8, height, depth);
    }

    static void sunFlare(SkillCast cast) {
        Location center = cast.getAim();
        double radius = cast.spec().radius();
        cast.telegraphs().drawCircle(center, radius, FLARE_WARNING, Material.YELLOW_CONCRETE, Color.fromARGB(90, 0xF2, 0xCC, 0x8F));
        cast.playSound(center, Sound.BLOCK_BEACON_ACTIVATE, 1, 1.6);
        cast.tasks().runLater(center, FLARE_WARNING, () -> {
            spawnBeam(cast, center, Material.OCHRE_FROGLIGHT, radius * 0.45, 2);
            spawnBeam(cast, center, Material.YELLOW_STAINED_GLASS, radius * 0.85, 1);
            spawnBeam(cast, center, Material.ORANGE_STAINED_GLASS, radius * 1.25, 1);
            for (Vector offset : ShapeMath.getRing(radius * 0.8, 14)) {
                Vector out = offset.clone().normalize();
                DisplayPose flame = DisplayPose.at(offset.getX(), 0.7, offset.getZ()).facing(out).turned(35, 0, 0).scaled(0.35, 1.8, 0.35);
                cast.stage().growBlock(center, Material.SHROOMLIGHT, flame, 2, 5);
            }
            ParticleEffects.spawnBurst(center.clone().add(0, 1, 0), Particle.FLAME, 90, 0.6, 0.18);
            ParticleEffects.spawnBurst(center.clone().add(0, 0.4, 0), Particle.LAVA, 18, radius / 2, 0);
            ParticleEffects.spawnBurst(center.clone().add(0, 1, 0), Particle.EXPLOSION, 3, 1, 0);
            cast.playSound(center, Sound.ITEM_FIRECHARGE_USE, 1.2, 0.6);
            cast.playSound(center, Sound.ENTITY_GENERIC_EXPLODE, 0.8, 1.2);
            cast.strikeCircle(center, radius, Impact.HEAVY, 0.6, 0.55);
        });
    }

    private static void spawnBeam(SkillCast cast, Location center, Material material, double width, int rise) {
        double height = 16;
        DisplayPose thin = DisplayPose.at(0, height / 2, 0).scaled(0.05, height, 0.05);
        BlockDisplay beam = cast.stage().spawnBlock(center, material, thin, 18);
        cast.stage().moveTo(beam, 1, rise, DisplayPose.at(0, height / 2, 0).turned(0, 30, 0).scaled(width, height, width));
        cast.stage().moveTo(beam, 8, 8, DisplayPose.at(0, height / 2, 0).turned(0, 80, 0).scaled(0.02, height, 0.02));
    }

    static void showWhirlpool(SkillCast cast) {
        Location center = cast.getAim();
        double radius = cast.spec().radius();
        int duration = cast.spec().durationTicks();
        int arms = 5;
        int perArm = 9;
        List<BlockDisplay> shards = new ArrayList<>();
        for (int i = 0; i < arms * perArm; i++) {
            Material material = i % 3 == 0 ? Material.SEA_LANTERN : i % 3 == 1 ? Material.CYAN_STAINED_GLASS : Material.PRISMARINE;
            shards.add(cast.stage().spawnBlock(center, material, whirlPose(i, arms, perArm, radius, 0).scaled(0.02), duration + 8));
        }
        cast.playSound(center, Sound.BLOCK_BUBBLE_COLUMN_WHIRLPOOL_INSIDE, 1.6, 0.8);
        cast.tasks().runTimer(center, 5, step -> {
            boolean ending = step * 5 >= duration;
            for (int i = 0; i < shards.size(); i++) {
                DisplayPose next = whirlPose(i, arms, perArm, radius, step + 1);
                cast.stage().moveTo(shards.get(i), 1, 5, ending ? next.scaled(0.02) : next);
            }
            ParticleEffects.spawnBurst(center.clone().add(0, 0.5, 0), Particle.SPLASH, 40, radius / 2, 0.1);
            ParticleEffects.spawnDust(center.clone().add(0, 0.8, 0), Season.SUMMER.primary(), 1.5f, 14, radius / 2.5);
            for (LivingEntity target : cast.combat().enemiesNear(cast.caster(), center, radius)) {
                Vector inward = center.toVector().subtract(target.getLocation().toVector());
                Vector pull = inward.lengthSquared() < 1 ? new Vector() : ShapeMath.flatten(inward).multiply(0.42);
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
    private static DisplayPose whirlPose(int index, int arms, int perArm, double radius, int step) {
        double along = (index / arms + 1.0) / perArm;
        double angle = 2 * Math.PI * (index % arms) / arms + along * 2.4 - step * 0.75;
        double distance = along * radius;
        return DisplayPose.at(Math.cos(angle) * distance, 0.15 + along * along * 1.3, Math.sin(angle) * distance)
                .turned(0, -Math.toDegrees(angle), 20).scaled(0.35, 0.18, 0.5 + along);
    }
}
