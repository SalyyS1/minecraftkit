package io.github.salyys1.seasons.seasonblades.skill;

import io.github.salyys1.seasons.common.Season;
import io.github.salyys1.seasons.common.fx.DisplayPose;
import io.github.salyys1.seasons.common.fx.ParticleEffects;
import io.github.salyys1.seasons.common.fx.ShapeMath;
import io.github.salyys1.seasons.seasonblades.combat.CombatManager.Impact;
import java.util.ArrayList;
import java.util.List;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;
import org.bukkit.util.Vector;

/** Autumn: slow and heavy. Every skill announces itself, and every hit is worth the wait. */
final class AutumnSkills {
    private static final List<Material> EMBERS =
            List.of(Material.MAGMA_BLOCK, Material.SHROOMLIGHT, Material.BLACKSTONE, Material.ORANGE_CONCRETE);
    private static final int WIND_UP = 6;
    private static final int CLEAVE_DEGREES = 160;

    private AutumnSkills() {
    }

    static void leafCyclone(SkillCast cast) {
        Player caster = cast.caster();
        double radius = cast.spec().radius();
        int duration = cast.spec().durationTicks();
        List<ItemDisplay> axes = new ArrayList<>();
        for (int i = 0; i < 4; i++) {
            ItemDisplay axe = cast.stage().spawnItem(cast.origin(), ItemStack.of(Material.GOLDEN_AXE), axePose(i, 0, radius), duration + 4);
            axe.setTeleportDuration(2);
            axes.add(axe);
        }
        cast.tasks().runTimer(caster, 2, step -> {
            Location feet = caster.getLocation();
            feet.setRotation(0, 0);
            for (int i = 0; i < axes.size(); i++) {
                axes.get(i).teleportAsync(feet);
                cast.stage().moveTo(axes.get(i), 1, 2, axePose(i, step + 1, radius));
            }
            showLeaves(feet.clone().add(0, 1, 0), 16, radius / 2);
            if (step % 5 == 0) {
                cast.playSound(feet, Sound.ENTITY_PLAYER_ATTACK_SWEEP, 1, 0.7);
                cast.strikeCircle(feet, radius, Impact.LIGHT, 0.25, 0.12);
            }
            return step * 2 < duration;
        });
    }

    private static DisplayPose axePose(int index, int step, double radius) {
        double angle = 360.0 * index / 4 + step * 42;
        double radians = Math.toRadians(angle);
        return DisplayPose.at(Math.sin(radians) * radius * 0.8, 1.1, Math.cos(radians) * radius * 0.8)
                .turned(0, angle, 0).turned(90, 0, 45).scaled(1.5);
    }

    private static void showLeaves(Location at, int count, double spread) {
        ParticleEffects.spawnBurst(at, Particle.TINTED_LEAVES, count / 2, spread, 0, Season.AUTUMN.primary());
        ParticleEffects.spawnBurst(at, Particle.TINTED_LEAVES, count - count / 2, spread, 0, Season.AUTUMN.accent());
    }

    static void harvestCleave(SkillCast cast) {
        double range = cast.spec().range();
        Location chest = cast.origin().clone().add(0, 1.1, 0);
        ItemStack blade = ItemStack.of(Material.GOLDEN_AXE);
        ItemDisplay axe = cast.stage().spawnItem(chest, blade, cleavePose(cast, -CLEAVE_DEGREES / 2.0, 1.6), WIND_UP + 10);
        cast.stage().moveTo(axe, 1, WIND_UP - 1, cleavePose(cast, -CLEAVE_DEGREES / 2.0 - 25, 3));
        cast.playSound(cast.origin(), Sound.ITEM_TRIDENT_RIPTIDE_1, 0.6, 0.5);
        cast.tasks().runLater(cast.origin(), WIND_UP, () -> {
            cast.stage().moveTo(axe, 1, 4, cleavePose(cast, 0, 3.2));
            cast.stage().moveTo(axe, 5, 3, cleavePose(cast, CLEAVE_DEGREES / 2.0, 2));
            cast.slashes().drawArc(chest, cast.forward(), range * 0.8, CLEAVE_DEGREES, 8, Material.ORANGE_CONCRETE, Material.SHROOMLIGHT);
            cast.slashes().drawArc(chest.clone().add(0, -0.35, 0), cast.forward(), range * 0.55, CLEAVE_DEGREES - 30, -10,
                    Material.YELLOW_CONCRETE, Material.OCHRE_FROGLIGHT);
            showLeaves(cast.getAhead(range / 2).add(0, 1.2, 0), 60, range / 3);
            cast.playSound(chest, Sound.ENTITY_PLAYER_ATTACK_SWEEP, 1.4, 0.5);
            cast.playSound(chest, Sound.ITEM_MACE_SMASH_AIR, 1, 0.8);
            for (LivingEntity target : cast.combat().enemiesNear(cast.caster(), cast.origin(), range + 1)) {
                Vector offset = target.getLocation().toVector().subtract(cast.origin().toVector());
                if (ShapeMath.inCone(offset, cast.forward(), range + target.getWidth() / 2, CLEAVE_DEGREES)) {
                    cast.strike(target, Impact.HEAVY, ShapeMath.flatten(offset).multiply(0.9).setY(0.38));
                }
            }
        });
    }

    private static DisplayPose cleavePose(SkillCast cast, double degrees, double size) {
        Vector out = cast.forward().clone().rotateAroundY(Math.toRadians(-degrees));
        return DisplayPose.at(out.clone().multiply(size * 0.65)).facing(out).turned(90, 0, 45).scaled(size);
    }

    static void moltenSlam(SkillCast cast) {
        Player caster = cast.caster();
        caster.setVelocity(cast.forward().clone().multiply(cast.spec().range() / 11).setY(0.85));
        cast.playSound(cast.origin(), Sound.ENTITY_BREEZE_JUMP, 1, 0.6);
        cast.tasks().runTimer(caster, 1, step -> {
            ParticleEffects.spawnBurst(caster.getLocation(), Particle.FLAME, 6, 0.25, 0.02);
            caster.setFallDistance(0);
            if (step == 9) {
                caster.setVelocity(caster.getVelocity().multiply(0.7).setY(-1.3));
            }
            boolean landed = step > 10 && cast.findGround(caster.getLocation()).distance(caster.getLocation()) < 0.4;
            if (!landed && step < 40) {
                return true;
            }
            showShockwave(cast, cast.findGround(caster.getLocation()));
            return false;
        });
    }

    private static void showShockwave(SkillCast cast, Location center) {
        double radius = cast.spec().radius();
        cast.playSound(center, Sound.ITEM_MACE_SMASH_GROUND_HEAVY, 1.5, 0.7);
        cast.playSound(center, Sound.ENTITY_GENERIC_EXPLODE, 0.7, 0.7);
        ParticleEffects.spawnBurst(center.clone().add(0, 0.3, 0), Particle.LAVA, 24, 1, 0);
        ParticleEffects.spawnBurst(center, Particle.DUST_PILLAR, 90, radius / 2.4, 0.1, Material.MAGMA_BLOCK.createBlockData());
        cast.strikeCircle(center, radius, Impact.HEAVY, 0.7, 0.62);
        cast.tasks().runTimer(center, 1, step -> {
            double distance = 1.1 + step * 0.75;
            if (distance > radius) {
                return false;
            }
            for (Vector offset : ShapeMath.getRing(distance, (int) (6 + distance * 3))) {
                Vector point = offset.rotateAroundY(step * 0.35);
                double height = SkillCast.randomBetween(0.7, 1.5) * (1.25 - distance / radius * 0.6);
                DisplayPose rock = DisplayPose.at(point.getX(), height * 0.3, point.getZ()).facing(point)
                        .turned(SkillCast.randomBetween(18, 40), SkillCast.randomBetween(-20, 20), SkillCast.randomBetween(-14, 14)).scaled(0.6, height, 0.45);
                cast.stage().growBlock(center, SkillCast.pickRandom(EMBERS), rock, 2, 9);
            }
            return true;
        });
    }
}
