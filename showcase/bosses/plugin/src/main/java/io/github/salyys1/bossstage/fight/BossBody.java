package io.github.salyys1.bossstage.fight;

import io.github.salyys1.bossstage.data.BossSpec;
import io.github.salyys1.bossstage.data.Charge;
import io.github.salyys1.bossstage.model.Puppet;
import io.github.salyys1.bossstage.shape.Facing;
import java.util.Objects;
import kr.toxicity.model.api.BetterModel;
import kr.toxicity.model.api.bukkit.platform.BukkitAdapter;
import kr.toxicity.model.api.tracker.EntityTracker;
import kr.toxicity.model.api.tracker.ModelScaler;
import kr.toxicity.model.api.tracker.TrackerModifier;
import kr.toxicity.model.api.tracker.TrackerUpdateAction;
import net.kyori.adventure.text.Component;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.attribute.Attribute;
import org.bukkit.entity.IronGolem;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Mob;
import org.bukkit.util.Vector;

/**
 * The boss in the world: an iron golem that players never see, and the model that follows it. The golem gives path
 * finding, a hitbox and vanilla damage; it also stays when the difficulty is peaceful.
 */
final class BossBody {
    private static final double GOLEM_HEIGHT = 2.7;
    /** Tags for data packs: every boss has "bossstage", and "bossstage.boss_tempest" tells which one it is. */
    private static final String TAG = "bossstage";
    private static final float TURN = 11;
    private static final float LOOK = 25;
    private static final int FLASH_COLOR = 0xFF9C8C;
    private static final int FLASH_TICKS = 3;

    private final Mob mob;
    private final EntityTracker tracker;
    private final Puppet puppet;
    private final double walkSpeed;
    private final String walkClip;
    private Vector before;
    private double speed;
    private int flash;

    BossBody(BossSpec spec, Component name, Location place) {
        var renderer = BetterModel.modelOrNull(spec.id());
        if (renderer == null) {
            throw new IllegalStateException("BetterModel has not loaded the model " + spec.id());
        }
        walkSpeed = spec.walkSpeed();
        mob = place.getWorld().spawn(place, IronGolem.class, golem -> {
            golem.setPersistent(false);
            golem.addScoreboardTag(TAG);
            golem.addScoreboardTag(TAG + "." + spec.id());
            golem.setRemoveWhenFarAway(false);
            golem.setSilent(true);
            golem.setVisibleByDefault(false);         // nobody sees the golem before the model hides it
            golem.customName(name);
            golem.setCustomNameVisible(false);
            set(golem, Attribute.SCALE, spec.height() / GOLEM_HEIGHT);
            set(golem, Attribute.MOVEMENT_SPEED, spec.speed());
            set(golem, Attribute.KNOCKBACK_RESISTANCE, 1);
            set(golem, Attribute.EXPLOSION_KNOCKBACK_RESISTANCE, 1);
            set(golem, Attribute.STEP_HEIGHT, 1.1);
            set(golem, Attribute.FOLLOW_RANGE, 48);
            Bukkit.getMobGoals().removeAllGoals(golem);
        });
        TrackerModifier modifier = TrackerModifier.builder().sightTrace(false).damageAnimation(false).damageTint(false).build();
        tracker = renderer.create(BukkitAdapter.adapt((LivingEntity) mob), modifier, made -> {
            made.scaler(ModelScaler.value((float) spec.scale()));
            made.bodyRotator().setValue(turning -> {
                turning.setPlayerMode(true);          // the model follows the body yaw that we set, without a delay
                turning.setMaxHead(LOOK);
            });
        });
        mob.setVisibleByDefault(true);
        puppet = new Puppet(tracker, spec.second().word());
        walkClip = puppet.has("walk") ? "walk" : "fly";
        before = place.toVector();
    }

    private static void set(LivingEntity entity, Attribute attribute, double value) {
        Objects.requireNonNull(entity.getAttribute(attribute), attribute::toString).setBaseValue(value);
    }

    Mob mob() {
        return mob;
    }

    Puppet puppet() {
        return puppet;
    }

    Location location() {
        return mob.getLocation();
    }

    boolean gone() {
        return !mob.isValid() || tracker.isClosed();
    }

    /** Walks or stands with the right loop. The walk clip keeps step with the real speed, so feet do not slide. */
    void tick() {
        Vector now = mob.getLocation().toVector();
        double moved = Math.hypot(now.getX() - before.getX(), now.getZ() - before.getZ()) * 20;
        before = now;
        speed += (moved - speed) * 0.25;
        puppet.loop(speed > 0.35 ? walkClip : "idle", () -> speed > 0.35 ? Math.clamp(speed / walkSpeed, 0.5, 2.2) : 1);
    }

    void walkTo(Location goal) {
        mob.getPathfinder().moveTo(goal, 1);
    }

    void stand() {
        mob.getPathfinder().stopPathfinding();
    }

    /** Turns a little towards a place. Returns the angle that is still missing. */
    float turnTo(Location goal) {
        Location own = mob.getLocation();
        float missing = Facing.turn(mob.getBodyYaw(), Facing.yawTowards(goal.getX() - own.getX(), goal.getZ() - own.getZ()));
        face(mob.getBodyYaw() + Math.clamp(missing, -TURN, TURN));
        return Math.abs(missing);
    }

    void face(float yaw) {
        mob.setRotation(yaw, 0);
        mob.setBodyYaw(yaw);
    }

    /** Particles that stream into a part of the body, for the moment before a blow. */
    void gather(Charge charge, Particle particle) {
        puppet.place(charge.from()).ifPresent(at -> {
            Location place = mob.getLocation().add(at.x, at.y, at.z);
            place.getWorld().spawnParticle(particle, place, 3, 0.35, 0.35, 0.35, 0.01);
        });
    }

    /** A short red flash. BetterModel can do this too, but its half a second hides the model from quick attackers. */
    void flash() {
        flash = FLASH_TICKS;
        tracker.update(TrackerUpdateAction.tint(FLASH_COLOR));
    }

    /** Ends the flash in time. Runs in every state, also while the boss dies. */
    void fade() {
        if (flash > 0 && --flash == 0) {
            tracker.update(TrackerUpdateAction.tint(0xFFFFFF));
        }
    }

    void remove() {
        tracker.close();
        mob.remove();
    }
}
