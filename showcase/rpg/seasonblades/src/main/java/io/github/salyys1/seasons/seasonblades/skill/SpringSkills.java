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
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;
import org.bukkit.util.Vector;

/** Spring: quick, close and kind. A dash to get in, a garden to stay alive, a whip to keep enemies there. */
final class SpringSkills {
    private static final List<Material> FLOWERS =
            List.of(Material.PINK_TULIP, Material.CHERRY_SAPLING, Material.PINK_TULIP, Material.OXEYE_DAISY, Material.FLOWERING_AZALEA);
    private static final int DASH_TICKS = 6;

    private SpringSkills() {
    }

    static void petalDash(Cast cast) {
        Player caster = cast.caster();
        Vector speed = cast.forward().clone().multiply(cast.spec().range() / DASH_TICKS);
        List<LivingEntity> hit = new ArrayList<>();
        cast.sound(cast.origin(), Sound.ENTITY_BREEZE_JUMP, 0.8, 1.5);
        cast.sound(cast.origin(), Sound.BLOCK_CHERRY_LEAVES_BREAK, 1.2, 0.8);
        cast.tasks().repeat(caster, 1, step -> {
            Location chest = caster.getLocation().add(0, 1, 0);
            if (step == DASH_TICKS) {
                caster.setVelocity(cast.forward().clone().multiply(0.2));
                cast.slashes().arc(chest, cast.forward(), 3, 200, 12, Material.PINK_CONCRETE, Material.WHITE_CONCRETE);
                Particles.burst(chest, Particle.CHERRY_LEAVES, 40, 1.2, 0);
                return false;
            }
            caster.setVelocity(speed.clone().setY(0.05));
            Particles.burst(chest, Particle.CHERRY_LEAVES, 14, 0.5, 0);
            Particles.dust(chest, Season.SPRING.primary(), 1.8f, 12, 0.35);
            petal(cast, chest);
            petal(cast, chest);
            cast.strikeOnce(caster.getLocation(), cast.spec().radius(), hit, offset -> true, Impact.LIGHT,
                    cast.side().multiply(hit.size() % 2 == 0 ? 0.35 : -0.35).setY(0.3));
            return true;
        });
    }

    private static void petal(Cast cast, Location from) {
        Pose start = Pose.at(0, 0, 0).turned(Cast.random(0, 90), Cast.random(0, 360), 0).scaled(0.28, 0.05, 0.2);
        Vector drift = new Vector(Cast.random(-1.4, 1.4), Cast.random(-0.9, 1), Cast.random(-1.4, 1.4));
        var petal = cast.stage().block(from, Material.PINK_CONCRETE_POWDER, start, 24);
        cast.stage().glide(petal, 1, 22, Pose.at(drift).turned(Cast.random(90, 270), Cast.random(0, 360), 0).scaled(0.02));
    }

    static void bloomCircle(Cast cast) {
        Location center = cast.ground(cast.origin());
        double radius = cast.spec().radius();
        int duration = cast.spec().durationTicks();
        cast.sound(center, Sound.BLOCK_AMETHYST_BLOCK_CHIME, 1.5, 0.9);
        cast.sound(center, Sound.ITEM_BONE_MEAL_USE, 1, 0.8);
        cast.telegraphs().disc(center, radius, duration, Color.fromARGB(80, 0xF2, 0x9B, 0xB2));
        for (Vector point : Shapes.ring(radius, 32)) {
            Pose stone = Pose.at(point.getX(), 0.05, point.getZ()).facing(point).scaled(radius * 0.2, 0.08, 0.16);
            cast.stage().sprout(center, Material.PINK_CONCRETE, stone, 6, duration);
        }
        for (int i = 0; i < 46; i++) {
            // The square root spreads the flowers evenly; without it they crowd in the middle.
            double distance = Math.sqrt(Cast.random(0.02, 1)) * radius * 0.95;
            double angle = Cast.random(0, 2 * Math.PI);
            double size = Cast.random(0.6, 1.05);
            Pose flower = Pose.at(Math.cos(angle) * distance, size / 2, Math.sin(angle) * distance)
                    .turned(0, Cast.random(0, 360), 0).scaled(size);
            cast.stage().sprout(center, Cast.pick(FLOWERS), flower, 4 + (int) (distance * 2), duration - 10);
        }
        cast.tasks().repeat(center, 5, step -> {
            Particles.burst(center.clone().add(0, 1.4, 0), Particle.CHERRY_LEAVES, 10, radius / 2.2, 0);
            Particles.burst(center.clone().add(0, 0.5, 0), Particle.HAPPY_VILLAGER, 6, radius / 2.5, 0);
            if (step % 2 == 0) {
                for (Player ally : center.getNearbyPlayers(radius)) {
                    cast.combat().heal(cast.fighter(), ally, cast.spec().power());
                }
            }
            return step * 5 < duration;
        });
    }

    static void thornWhip(Cast cast) {
        double length = cast.spec().range();
        List<LivingEntity> hit = new ArrayList<>();
        Vector pull = cast.forward().clone().multiply(-0.85).setY(0.32);
        cast.sound(cast.origin(), Sound.ENTITY_FISHING_BOBBER_THROW, 1.2, 0.5);
        cast.tasks().repeat(cast.origin(), 1, step -> {
            double distance = 1.2 + step * 1.1;
            if (distance > length) {
                return false;
            }
            Location base = cast.ground(cast.ahead(distance));
            for (int side = -1; side <= 1; side += 2) {
                double height = Cast.random(1.3, 2.3);
                double lean = side * Cast.random(14, 38);
                Vector foot = cast.side().multiply(side * 0.35);
                Pose thorn = Pose.at(foot.getX(), height * 0.4, foot.getZ())
                        .facing(cast.forward()).turned(28, 0, -lean).scaled(0.24, height, 0.24);
                cast.stage().sprout(base, side < 0 ? Material.MOSS_BLOCK : Material.MANGROVE_ROOTS, thorn, 3, 9);
                cast.stage().sprout(base, Material.FLOWERING_AZALEA_LEAVES,
                        Pose.at(foot.getX() * 2, height * 0.8, foot.getZ() * 2).turned(20, 45, lean).scaled(0.5), 4, 8);
            }
            Particles.burst(base.clone().add(0, 0.6, 0), Particle.BLOCK, 8, 0.4, 0, Material.MOSS_BLOCK.createBlockData());
            cast.sound(base, Sound.BLOCK_ROOTS_BREAK, 0.9, 0.7 + step * 0.05);
            cast.strikeOnce(base, 2.5, hit,
                    offset -> Shapes.inLane(offset, cast.forward(), distance + 1, cast.spec().radius() * 2), Impact.HEAVY, pull);
            return true;
        });
    }
}
