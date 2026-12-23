package io.github.salyys1.seasons.seasonblades.skill;

import io.github.salyys1.seasons.common.Season;
import io.github.salyys1.seasons.common.fx.DisplayPose;
import io.github.salyys1.seasons.common.fx.ParticleEffects;
import io.github.salyys1.seasons.common.fx.ShapeMath;
import io.github.salyys1.seasons.seasonblades.combat.CombatManager.Impact;
import java.util.ArrayList;
import java.util.List;
import org.bukkit.Color;
import org.bukkit.FluidCollisionMode;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.entity.BlockDisplay;
import org.bukkit.entity.LivingEntity;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.util.RayTraceResult;
import org.bukkit.util.Vector;

/** Winter: distance. Slow them, wall them off, and let the weather do the rest. */
final class WinterSkills {
    private static final double LANCE_SPEED = 1.8;
    private static final double WALL_DISTANCE = 3;

    private WinterSkills() {
    }

    static void frostLance(SkillCast cast) {
        Location hand = cast.origin().clone().add(0, 1.3, 0);
        RayTraceResult wall = hand.getWorld()
                .rayTraceBlocks(hand, cast.forward(), cast.spec().range(), FluidCollisionMode.NEVER, true);
        double length = wall == null ? cast.spec().range() : wall.getHitPosition().distance(hand.toVector());
        int flight = Math.max(2, (int) Math.ceil(length / LANCE_SPEED));
        spawnShard(cast, hand, Material.BLUE_ICE, length, flight, 0.55, 3, 0);
        spawnShard(cast, hand, Material.PACKED_ICE, length, flight, 0.32, 4.2, 45);
        spawnShard(cast, hand, Material.LIGHT_BLUE_STAINED_GLASS, length, flight, 0.95, 2, 20);
        cast.playSound(hand, Sound.ITEM_TRIDENT_THROW, 1.2, 1.4);
        cast.playSound(hand, Sound.BLOCK_GLASS_BREAK, 0.7, 1.6);
        List<LivingEntity> hit = new ArrayList<>();
        Vector push = cast.forward().clone().multiply(0.55).setY(0.2);
        cast.tasks().runTimer(cast.origin(), 1, step -> {
            double distance = Math.min(length, step * LANCE_SPEED);
            Location tip = hand.clone().add(cast.forward().clone().multiply(distance));
            ParticleEffects.spawnBurst(tip, Particle.SNOWFLAKE, 10, 0.2, 0.04);
            ParticleEffects.spawnDust(tip, Season.WINTER.primary(), 1.4f, 6, 0.2);
            spawnCrystal(cast, cast.findGround(cast.getAhead(distance + 1)), step);
            cast.strikeOnce(cast.getAhead(distance), 3, hit,
                    offset -> ShapeMath.inLane(offset, cast.forward(), distance + 1, cast.spec().radius() * 2), Impact.HEAVY, push);
            hit.forEach(target -> chill(target, 40));
            if (step < flight) {
                return true;
            }
            ParticleEffects.spawnBurst(tip, Particle.BLOCK, 40, 0.4, 0, Material.BLUE_ICE.createBlockData());
            cast.playSound(tip, Sound.BLOCK_GLASS_BREAK, 1, 0.8);
            return false;
        });
    }

    private static void spawnShard(
            SkillCast cast, Location from, Material material, double length, int flight, double thick, double size, double roll) {
        DisplayPose start = DisplayPose.at(cast.forward().clone().multiply(0.8)).facing(cast.forward()).turned(0, 0, roll).scaled(thick, thick, size);
        DisplayPose end = new DisplayPose(cast.forward().clone().multiply(length).toVector3f(), start.rotation(), start.scale());
        BlockDisplay shard = cast.stage().spawnBlock(from, material, start, flight + 2);
        cast.stage().moveTo(shard, 1, flight, end);
    }

    /** Ice that stays behind on the ground for a moment, left and right in turn, and shows the path of the lance. */
    private static void spawnCrystal(SkillCast cast, Location ground, int step) {
        int side = step % 2 == 0 ? 1 : -1;
        double height = SkillCast.randomBetween(0.9, 1.7);
        Vector foot = cast.getSide().multiply(side * 0.45);
        DisplayPose crystal = DisplayPose.at(foot.getX(), height * 0.35, foot.getZ()).facing(cast.forward())
                .turned(SkillCast.randomBetween(15, 35), SkillCast.randomBetween(0, 45), side * SkillCast.randomBetween(10, 30)).scaled(0.35, height, 0.35);
        cast.stage().growBlock(ground, side > 0 ? Material.BLUE_ICE : Material.PACKED_ICE, crystal, 2, 16);
    }

    private static void chill(LivingEntity target, int ticks) {
        target.addPotionEffect(new PotionEffect(PotionEffectType.SLOWNESS, ticks, 2, true, false));
        target.setFreezeTicks(Math.max(target.getFreezeTicks(), ticks + 60));
    }

    static void iceWall(SkillCast cast) {
        double half = cast.spec().radius();
        int duration = cast.spec().durationTicks();
        Location middle = cast.getAhead(WALL_DISTANCE);
        cast.playSound(middle, Sound.BLOCK_GLASS_PLACE, 1.4, 0.5);
        cast.playSound(middle, Sound.ENTITY_PLAYER_HURT_FREEZE, 1, 0.6);
        int pillars = (int) Math.ceil(half * 2 / 0.75);
        for (int i = 0; i < pillars; i++) {
            double across = -half + (i + 0.5) * 2 * half / pillars;
            Location foot = cast.findGround(middle.clone().add(cast.getSide().multiply(across)));
            double height = SkillCast.randomBetween(2.6, 3.9) - Math.abs(across) * 0.22;
            DisplayPose pillar = DisplayPose.at(0, height / 2 - 0.2, 0).facing(cast.forward())
                    .turned(SkillCast.randomBetween(-9, 5), SkillCast.randomBetween(-18, 18), SkillCast.randomBetween(-8, 8)).scaled(0.95, height, 0.8);
            cast.stage().growBlock(foot, i % 2 == 0 ? Material.PACKED_ICE : Material.BLUE_ICE, pillar, 4 + i % 3, duration);
            cast.stage().growBlock(foot, Material.LIGHT_BLUE_STAINED_GLASS,
                    DisplayPose.at(cast.forward().clone().multiply(0.55).setY(0.5)).facing(cast.forward())
                            .turned(32, SkillCast.randomBetween(-30, 30), 0).scaled(0.4, SkillCast.randomBetween(1.2, 2), 0.4), 6, duration - 2);
            ParticleEffects.spawnBurst(foot.clone().add(0, 1, 0), Particle.SNOWFLAKE, 14, 0.5, 0.05);
        }
        cast.strikeOnce(middle, half + 1, new ArrayList<>(), offset -> wallSide(cast, offset, half) != 0,
                Impact.HEAVY, cast.forward().clone().multiply(0.8).setY(0.35));
        cast.tasks().runTimer(middle, 2, step -> {
            for (LivingEntity target : cast.combat().enemiesNear(cast.caster(), middle, half + 1)) {
                int side = wallSide(cast, target.getLocation().toVector().subtract(cast.origin().toVector()), half);
                if (side != 0) {
                    target.setVelocity(cast.forward().clone().multiply(0.32 * side).setY(Math.min(0, target.getVelocity().getY())));
                    chill(target, 20);
                }
            }
            if (step * 2 < duration) {
                return true;
            }
            cast.playSound(middle, Sound.BLOCK_GLASS_BREAK, 1.6, 0.6);
            ParticleEffects.spawnBurst(middle.clone().add(0, 1.3, 0), Particle.BLOCK, 120, half / 2, 0, Material.PACKED_ICE.createBlockData());
            return false;
        });
    }

    /** 1 behind the wall, -1 in front of it, 0 when not touching it. The wall is maths, so no world block changes. */
    private static int wallSide(SkillCast cast, Vector offset, double half) {
        double depth = offset.dot(cast.forward()) - WALL_DISTANCE;
        boolean beside = Math.abs(offset.dot(cast.getSide())) > half || offset.getY() > 3.2;
        return beside || Math.abs(depth) > 0.9 ? 0 : depth >= 0 ? 1 : -1;
    }

    static void showBlizzard(SkillCast cast) {
        Location center = cast.getAim();
        double radius = cast.spec().radius();
        int duration = cast.spec().durationTicks();
        cast.telegraphs().drawCircle(center, radius, 14, Material.LIGHT_BLUE_CONCRETE, Color.fromARGB(70, 0x7F, 0xB7, 0xE6));
        cast.playSound(center, Sound.ENTITY_BREEZE_WIND_BURST, 1, 0.6);
        cast.tasks().runTimer(center, 2, step -> {
            Location sky = center.clone().add(0, 2.5, 0);
            ParticleEffects.spawnBurst(sky, Particle.SNOWFLAKE, 34, radius / 2, 0.06);
            ParticleEffects.spawnBurst(sky, Particle.ITEM_SNOWBALL, 12, radius / 2, 0);
            dropIcicle(cast, center, radius);
            dropIcicle(cast, center, radius);
            if (step >= 7 && step % 5 == 2) {
                cast.playSound(center, Sound.BLOCK_GLASS_BREAK, 0.8, 1.3);
                cast.strikeCircle(center, radius, Impact.LIGHT, 0, 0);
                cast.combat().enemiesNear(cast.caster(), center, radius).forEach(target -> chill(target, 30));
            }
            return step * 2 < duration;
        });
    }

    private static void dropIcicle(SkillCast cast, Location center, double radius) {
        double angle = SkillCast.randomBetween(0, 2 * Math.PI);
        double distance = Math.sqrt(SkillCast.randomBetween(0, 1)) * radius;
        double x = Math.cos(angle) * distance;
        double z = Math.sin(angle) * distance;
        double size = SkillCast.randomBetween(1, 2);
        DisplayPose high = DisplayPose.at(x + 1.6, 8, z).turned(0, SkillCast.randomBetween(0, 90), 12).scaled(0.24, size, 0.24);
        DisplayPose low = new DisplayPose(DisplayPose.at(x, size * 0.35, z).offset(), high.rotation(), high.scale());
        Material material = SkillCast.randomBetween(0, 1) < 0.5 ? Material.BLUE_ICE : Material.PACKED_ICE;
        cast.stage().moveTo(cast.stage().spawnBlock(center, material, high, 16), 1, 7, low);
    }
}
