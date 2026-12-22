package io.github.salyys1.seasons.seasonblades.skill;

import io.github.salyys1.seasons.common.fx.Shapes;
import io.github.salyys1.seasons.common.fx.Slashes;
import io.github.salyys1.seasons.common.fx.Stage;
import io.github.salyys1.seasons.common.fx.Telegraphs;
import io.github.salyys1.seasons.common.task.Tasks;
import io.github.salyys1.seasons.seasonblades.Fighter;
import io.github.salyys1.seasons.seasonblades.combat.Combat;
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;
import java.util.function.Predicate;
import org.bukkit.FluidCollisionMode;
import org.bukkit.Location;
import org.bukkit.Sound;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;
import org.bukkit.util.RayTraceResult;
import org.bukkit.util.Vector;

/**
 * One use of a skill: who, with which numbers, and the tools to make it happen.
 * Position and direction are fixed when the cast starts, so turning the camera does not bend a running skill.
 */
public record Cast(
        Player caster, Fighter fighter, SkillSpec spec, Location origin, Vector forward,
        Combat combat, Tasks tasks, Stage stage, Slashes slashes, Telegraphs telegraphs) {

    static Cast of(
            Player caster, Fighter fighter, SkillSpec spec, Combat combat, Tasks tasks, Stage stage, Slashes slashes,
            Telegraphs telegraphs) {
        return new Cast(caster, fighter, spec, caster.getLocation(), Shapes.flat(caster.getLocation().getDirection()),
                combat, tasks, stage, slashes, telegraphs);
    }

    /** Horizontal direction to the right of the cast. */
    Vector side() {
        return new Vector(-forward.getZ(), 0, forward.getX());
    }

    /** A point in front of the origin, on the ground plane of the caster. */
    Location ahead(double distance) {
        return origin.clone().add(forward.clone().multiply(distance));
    }

    /** Where the player looks, limited to the skill's range and moved down to the ground. */
    Location aim() {
        Location eye = caster.getEyeLocation();
        RayTraceResult hit = caster.getWorld()
                .rayTraceBlocks(eye, eye.getDirection(), spec.range(), FluidCollisionMode.NEVER, true);
        Location target = hit == null
                ? eye.clone().add(eye.getDirection().multiply(spec.range()))
                : hit.getHitPosition().toLocation(eye.getWorld()).subtract(eye.getDirection().multiply(0.1));
        return ground(target);
    }

    /** The surface below a point, or the caster's height when there is none within 24 blocks. */
    Location ground(Location point) {
        RayTraceResult hit = point.getWorld().rayTraceBlocks(
                point.clone().add(0, 0.5, 0), new Vector(0, -1, 0), 24, FluidCollisionMode.NEVER, true);
        Location ground = point.clone();
        ground.setY(hit == null ? origin.getY() : hit.getHitPosition().getY());
        return ground;
    }

    /** Hits every enemy in a circle. A heavy hit throws outwards from the centre. */
    void strikeCircle(Location center, double radius, Combat.Impact impact, double push, double lift) {
        for (LivingEntity target : combat.enemiesNear(caster, center, radius + 1)) {
            Vector offset = target.getLocation().toVector().subtract(center.toVector());
            if (Shapes.inCircle(offset, radius + target.getWidth() / 2)) {
                strike(target, impact, Shapes.flat(offset).multiply(push).setY(lift));
            }
        }
    }

    /** Hits enemies near a point once per cast: {@code alreadyHit} is shared between the steps of a moving skill. */
    void strikeOnce(Location at, double radius, List<LivingEntity> alreadyHit, Predicate<Vector> area, Combat.Impact impact, Vector push) {
        for (LivingEntity target : combat.enemiesNear(caster, at, radius)) {
            Vector offset = target.getLocation().toVector().subtract(origin.toVector());
            if (!alreadyHit.contains(target) && area.test(offset)) {
                alreadyHit.add(target);
                strike(target, impact, push);
            }
        }
    }

    void strike(LivingEntity target, Combat.Impact impact, Vector push) {
        combat.strike(caster, fighter, target, spec.power(), impact, push);
    }

    void sound(Location at, Sound sound, double volume, double pitch) {
        at.getWorld().playSound(at, sound, (float) volume, (float) pitch);
    }

    static double random(double from, double to) {
        return ThreadLocalRandom.current().nextDouble(from, to);
    }

    static <T> T pick(List<T> options) {
        return options.get(ThreadLocalRandom.current().nextInt(options.size()));
    }
}
