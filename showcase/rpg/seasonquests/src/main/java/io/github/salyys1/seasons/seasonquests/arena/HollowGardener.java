package io.github.salyys1.seasons.seasonquests.arena;

import io.github.salyys1.seasons.common.fx.DisplayPose;
import io.github.salyys1.seasons.common.fx.DisplaySpawner;
import io.github.salyys1.seasons.common.fx.GroundWarnings;
import io.github.salyys1.seasons.common.fx.ParticleEffects;
import io.github.salyys1.seasons.common.fx.ShapeMath;
import io.github.salyys1.seasons.common.fx.SlashEffects;
import io.github.salyys1.seasons.common.mob.HealthBar;
import io.github.salyys1.seasons.common.mob.SlamAttack;
import io.github.salyys1.seasons.common.task.TaskScheduler;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.entity.BlockDisplay;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.util.Vector;

/**
 * The boss of The Withering. Vanilla AI walks and swings the scythe; this class adds a crown of dead flowers and the
 * attacks from {@link BossPattern}. Every attack marks the ground first and hits exactly the marked area.
 */
final class HollowGardener {
    private static final int PETALS = 10;
    private static final double SLAM_RADIUS = 6;
    private static final double LANE_LENGTH = 15;
    private static final double LANE_WIDTH = 3.6;
    private static final double ROT_RADIUS = 2.3;

    private final LivingEntity body;
    private final double damage;
    private final Location arena;
    private final double arenaRadius;
    private final TaskScheduler tasks;
    private final DisplaySpawner stage;
    private final SlashEffects slashes;
    private final GroundWarnings telegraphs;
    private final Runnable summon;
    private final BossPattern pattern = new BossPattern();
    private final List<BlockDisplay> crown = new ArrayList<>();
    private int nextAttack = 60;

    /** @param summon asks the event for minions, because the event has to count them */
    HollowGardener(
            LivingEntity body, double damage, Location arena, double arenaRadius, TaskScheduler tasks, DisplaySpawner stage,
            GroundWarnings telegraphs, Runnable summon) {
        this.body = body;
        this.damage = damage;
        this.arena = arena;
        this.arenaRadius = arenaRadius;
        this.tasks = tasks;
        this.stage = stage;
        this.slashes = new SlashEffects(stage);
        this.telegraphs = telegraphs;
        this.summon = summon;
    }

    void start(int maxTicks) {
        for (int i = 0; i < PETALS; i++) {
            Material material = i % 2 == 0 ? Material.WITHER_ROSE : Material.DEAD_BUSH;
            BlockDisplay petal = stage.spawnBlock(body.getLocation(), material, crownPose(i, 0), maxTicks);
            petal.setTeleportDuration(3);
            crown.add(petal);
        }
        body.getWorld().playSound(body.getLocation(), Sound.ENTITY_WITHER_SPAWN, 1, 0.7f);
        // The crown owns the timer, not the boss: it has to outlive the boss by one step to remove itself.
        tasks.runTimer(crown.getFirst(), 2, this::tick);
    }

    private boolean tick(int step) {
        if (!body.isValid()) {
            crown.forEach(BlockDisplay::remove);
            return false;
        }
        Location feet = body.getLocation();
        Location anchor = feet.clone();
        anchor.setRotation(0, 0);
        for (int i = 0; i < crown.size(); i++) {
            crown.get(i).teleportAsync(anchor);
            stage.moveTo(crown.get(i), 1, 2, crownPose(i, step + 1));
        }
        if (step % 4 == 0) {
            ParticleEffects.spawnBurst(feet.clone().add(0, 2, 0), pattern.isEnraged() ? Particle.SOUL_FIRE_FLAME : Particle.ASH, 6, 0.8, 0.01);
            ParticleEffects.spawnBurst(feet.clone().add(0, 4, 0), Particle.PALE_OAK_LEAVES, 3, 1.2, 0);
        }
        nextAttack -= 2;
        if (nextAttack <= 0) {
            attack();
        }
        return true;
    }

    private DisplayPose crownPose(int index, int step) {
        double angle = 2 * Math.PI * index / PETALS + step * 0.13;
        double height = body.getHeight() + 0.1 + 0.25 * Math.sin(step * 0.2 + index);
        return DisplayPose.at(Math.cos(angle) * 1.5, height, Math.sin(angle) * 1.5)
                .turned(0, -Math.toDegrees(angle), -25).scaled(1.1);
    }

    private void attack() {
        boolean wasEnraged = pattern.isEnraged();
        BossPattern.Attack attack = pattern.nextAttack(body.getHealth() / HealthBar.maxHealth(body));
        if (!wasEnraged && pattern.isEnraged()) {
            enrage();
        }
        nextAttack = pattern.pauseTicks();
        switch (attack) {
            case SLAM -> slam();
            case SCYTHE -> scythe();
            case ROT_RAIN -> rotRain();
            case SUMMON -> {
                body.getWorld().playSound(body.getLocation(), Sound.ENTITY_EVOKER_PREPARE_SUMMON, 1.2f, 0.7f);
                summon.run();
            }
        }
    }

    private void enrage() {
        Location feet = body.getLocation();
        body.getWorld().playSound(feet, Sound.ENTITY_WITHER_AMBIENT, 1.4f, 0.6f);
        ParticleEffects.spawnBurst(feet.clone().add(0, 2.5, 0), Particle.SOUL_FIRE_FLAME, 120, 0.8, 0.15);
        ParticleEffects.spawnBurst(feet.clone().add(0, 1, 0), Particle.SONIC_BOOM, 1, 0, 0);
    }

    /** Stands still while an attack is announced, so the marking and the body tell the same story. */
    private void root(int ticks) {
        body.addPotionEffect(new PotionEffect(PotionEffectType.SLOWNESS, ticks, 9, false, false));
    }

    private void slam() {
        int warning = 32;
        Location center = body.getLocation();
        root(warning);
        body.getWorld().playSound(center, Sound.ENTITY_WARDEN_SONIC_CHARGE, 1.2f, 0.8f);
        telegraphs.drawCircle(center, SLAM_RADIUS, warning, Material.RED_CONCRETE, SlamAttack.DANGER);
        tasks.runLater(body, warning, () -> {
            SlamAttack.hitPlayers(body, center, SLAM_RADIUS, damage * 1.6);
            for (int ring = 1; ring <= 4; ring++) {
                for (Vector offset : ShapeMath.getRing(ring * 1.4, 5 + ring * 4)) {
                    double height = randomBetween(0.7, 1.9);
                    DisplayPose root = DisplayPose.at(offset.getX(), height * 0.3, offset.getZ()).facing(offset)
                            .turned(randomBetween(15, 45), 0, randomBetween(-20, 20)).scaled(0.4, height, 0.4);
                    stage.growBlock(center, ring % 2 == 0 ? Material.PALE_OAK_WOOD : Material.MANGROVE_ROOTS, root, 1 + ring, 10);
                }
            }
        });
    }

    private void scythe() {
        Player target = nearestPlayer();
        if (target == null) {
            return;
        }
        int warning = pattern.isEnraged() ? 20 : 26;
        Location start = body.getLocation();
        Vector forward = ShapeMath.flatten(target.getLocation().toVector().subtract(start.toVector()));
        root(warning);
        body.getWorld().playSound(start, Sound.ITEM_TRIDENT_RIPTIDE_1, 1.2f, 0.5f);
        telegraphs.drawLane(start, forward, LANE_LENGTH, LANE_WIDTH, warning, Material.RED_CONCRETE, SlamAttack.DANGER);
        tasks.runLater(body, warning, () -> {
            body.removePotionEffect(PotionEffectType.SLOWNESS);
            body.setVelocity(forward.clone().multiply(1.9).setY(0.12));
            body.getWorld().playSound(start, Sound.ENTITY_PLAYER_ATTACK_SWEEP, 1.6f, 0.4f);
            for (int i = 0; i < 4; i++) {
                Location cut = start.clone().add(forward.clone().multiply(1.5 + i * 3.8)).add(0, 1.3, 0);
                int side = i % 2 == 0 ? 1 : -1;
                tasks.runLater(cut, 1 + i * 2L, () -> slashes.drawArc(cut, forward, 2.6, 170, 28 * side,
                        Material.BLACK_CONCRETE, Material.RED_CONCRETE));
            }
            for (Player player : arena.getNearbyPlayers(arenaRadius + 8)) {
                Vector offset = player.getLocation().toVector().subtract(start.toVector());
                if (ShapeMath.inLane(offset, forward, LANE_LENGTH, LANE_WIDTH) && Math.abs(offset.getY()) < 3) {
                    player.damage(damage * 1.4, body);
                    player.addPotionEffect(new PotionEffect(PotionEffectType.WITHER, 60, 0));
                }
            }
        });
    }

    private void rotRain() {
        int warning = 28;
        List<Location> marks = new ArrayList<>();
        for (Player player : arena.getNearbyPlayers(arenaRadius)) {
            marks.add(player.getLocation());
        }
        for (int i = 0; i < (pattern.isEnraged() ? 8 : 5); i++) {
            double angle = randomBetween(0, 2 * Math.PI);
            double distance = Math.sqrt(randomBetween(0, 1)) * arenaRadius * 0.75;
            marks.add(arena.clone().add(Math.cos(angle) * distance, 0, Math.sin(angle) * distance));
        }
        body.getWorld().playSound(body.getLocation(), Sound.ENTITY_WITHER_SHOOT, 1, 0.5f);
        for (Location mark : marks) {
            // The arena floor is flat by definition; a jumping player must not lift the marking into the air.
            mark.setY(arena.getY());
            telegraphs.drawCircle(mark, ROT_RADIUS, warning, Material.RED_CONCRETE, SlamAttack.DANGER);
            DisplayPose high = DisplayPose.at(0, 13, 0).turned(12, randomBetween(0, 90), 12).scaled(1.1, 2.6, 1.1);
            BlockDisplay seed = stage.spawnBlock(mark, Material.CRYING_OBSIDIAN, high, warning + 2);
            stage.moveTo(seed, warning - 9, 8, DisplayPose.at(0, 0.6, 0).turned(12, randomBetween(0, 90), 12).scaled(1.1, 2.6, 1.1));
            tasks.runLater(mark, warning, () -> {
                SlamAttack.hitPlayers(body, mark, ROT_RADIUS, damage);
                stage.growBlock(mark, Material.WITHER_ROSE, DisplayPose.at(0, 0.7, 0).scaled(1.5), 3, 16);
            });
        }
    }

    private Player nearestPlayer() {
        Location feet = body.getLocation();
        return arena.getNearbyPlayers(arenaRadius).stream()
                .filter(player -> !player.isDead() && !player.getGameMode().isInvulnerable())
                .min(Comparator.comparingDouble(player -> player.getLocation().distanceSquared(feet)))
                .orElse(null);
    }

    /** Spring comes back: the arena blooms outwards from the place where the boss fell. */
    static void showBloom(Location center, double radius, DisplaySpawner stage, TaskScheduler tasks) {
        List<Material> flowers = List.of(Material.PINK_TULIP, Material.CORNFLOWER, Material.ORANGE_TULIP,
                Material.OXEYE_DAISY, Material.ALLIUM, Material.DANDELION);
        center.getWorld().playSound(center, Sound.BLOCK_AMETHYST_BLOCK_RESONATE, 2, 0.8f);
        tasks.runTimer(center, 2, step -> {
            double distance = 0.8 + step * 0.9;
            for (Vector offset : ShapeMath.getRing(distance, (int) (4 + distance * 2.2))) {
                double size = randomBetween(0.7, 1.3);
                Vector at = offset.rotateAroundY(step * 0.7);
                stage.growBlock(center, flowers.get(ThreadLocalRandom.current().nextInt(flowers.size())),
                        DisplayPose.at(at.getX(), size / 2, at.getZ()).turned(0, randomBetween(0, 360), 0).scaled(size), 5, 120 - step);
            }
            ParticleEffects.spawnBurst(center.clone().add(0, 3, 0), Particle.CHERRY_LEAVES, 30, distance / 1.6, 0);
            return distance < radius * 0.8;
        });
    }

    private static double randomBetween(double from, double to) {
        return ThreadLocalRandom.current().nextDouble(from, to);
    }
}
