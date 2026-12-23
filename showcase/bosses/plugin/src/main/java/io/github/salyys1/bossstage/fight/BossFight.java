package io.github.salyys1.bossstage.fight;

import io.github.salyys1.bossstage.data.BossSpec;
import io.github.salyys1.bossstage.data.HitSpec;
import io.github.salyys1.bossstage.data.SkillSpec;
import io.github.salyys1.bossstage.shape.Facing;
import java.util.Comparator;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.entity.Player;

/** One living boss from its entrance to its loot. Call {@link #tick()} every server tick until it returns false. */
public final class BossFight {
    private enum State { ENTER, FIGHT, CAST, TAUNT, CHANGE, DYING }

    private static final double HEAL_SHARE = 0.05;
    private static final int HURT_PAUSE = 30;
    private static final int LIE_DOWN = 24;
    /** Clients need a moment to get the model before a preview starts. */
    private static final int PREVIEW_WAIT = 10;
    private static final String TAUNT_CLIP = "laugh";
    private static final double TAUNT_CHANCE = 0.35;

    private final BossSpec spec;
    private final FightRules rules;
    private final HitApplier hits;
    private final SkillPicker picker;
    private final BossBody body;
    private final HealthBar bar;
    private final Location home;
    private final boolean preview;

    private State state = State.ENTER;
    private int stateTicks;
    private long tick;
    private double health;
    private int phase = 1;
    private long nextSkillAt;
    private long hurtAt = -HURT_PAUSE;
    private long lastTargetAt;
    private UUID wanted;
    private Player target;
    private Cast cast;
    private int touched;
    private SkillSpec waiting;

    /** @param preview a preview stands still, hurts nobody and leaves after the skill that is started on it */
    public BossFight(BossSpec spec, FightRules rules, Location place, boolean preview) {
        this.spec = spec;
        this.rules = rules;
        this.preview = preview;
        health = spec.health();
        hits = new HitApplier(preview ? 0 : rules.damage());
        picker = new SkillPicker(spec.skills(), ThreadLocalRandom.current());
        home = place.clone();
        body = new BossBody(spec, Component.text(spec.name().in(rules.language()), TextColor.color(spec.barColor())), place);
        bar = new HealthBar(spec, rules.language());
        body.face(place.getYaw());
        body.puppet().loop("idle", () -> 1);
        if (preview) {
            state = State.FIGHT;
        } else {
            enter(State.ENTER, "spawn", false);
        }
    }

    public BossSpec spec() {
        return spec;
    }

    public UUID id() {
        return body.mob().getUniqueId();
    }

    public Location location() {
        return body.location();
    }

    public boolean preview() {
        return preview;
    }

    public double health() {
        return health;
    }

    public int phase() {
        return phase;
    }

    /** @return false when the fight is over and everything has been removed */
    public boolean tick() {
        tick++;
        if (body.gone()) {
            remove();
            return false;
        }
        body.fade();
        if (!preview && tick % 5 == 0) {
            bar.update(health / spec.health(), body.location().getNearbyPlayers(rules.sight()));
        }
        switch (state) {
            case ENTER, CHANGE, TAUNT -> {
                body.stand();
                if (--stateTicks <= 0) {
                    if (state == State.CHANGE) {
                        body.puppet().parts(spec.second().hide(), false);        // until now they were part of the show
                    }
                    state = State.FIGHT;
                    nextSkillAt = tick + 10;
                }
            }
            case CAST -> tickCast();
            case FIGHT -> tickFight();
            case DYING -> {
                body.stand();
                if (--stateTicks <= 0) {
                    leave();
                    return false;
                }
            }
        }
        if (state == State.DYING) {
            return true;
        }
        body.tick();
        return !(preview && state == State.FIGHT && cast == null && tick > 40 && waiting == null && finishPreview());
    }

    private boolean finishPreview() {
        remove();
        return true;
    }

    // ------------------------------------------------------------------ fighting

    private void tickFight() {
        if (preview) {
            if (waiting != null && tick >= PREVIEW_WAIT) {
                start(waiting);
                waiting = null;
            }
            return;
        }
        if (tick % 10 == 0 || target == null) {
            target = chooseTarget();
        }
        if (target == null || !HitApplier.canHit(target) || !target.getWorld().equals(home.getWorld())) {
            target = null;
            wait(tick - lastTargetAt > rules.resetAfter() * 20);
            return;
        }
        lastTargetAt = tick;
        Location goal = target.getLocation();
        double distance = Math.hypot(goal.getX() - body.location().getX(), goal.getZ() - body.location().getZ());
        SkillSpec skill = tick >= nextSkillAt ? picker.pick(phase, distance, tick).orElse(null) : null;
        if (skill != null) {
            body.stand();
            if (body.turnTo(goal) < 14) {
                start(skill);
            }
        } else if (distance > spec.width() / 2 + 2) {
            body.walkTo(goal);
        } else {
            body.stand();
            body.turnTo(goal);
        }
    }

    /** Nobody to fight: stand, and after a while go home and recover. Once healed, the next fight starts from the beginning. */
    private void wait(boolean goHome) {
        if (!goHome || body.location().distanceSquared(home) < 4) {
            body.stand();
        } else {
            body.walkTo(home);
        }
        if (goHome && health < spec.health()) {
            health = Math.min(spec.health(), health + spec.health() * 0.002);
            if (health >= spec.health() && phase > 1) {
                phase = 1;
                body.puppet().secondPhase(false);
                look(false);
            }
        }
    }

    /** The last player who hurt the boss is preferred, otherwise the nearest one. */
    private Player chooseTarget() {
        Location own = body.location();
        var near = own.getNearbyPlayers(rules.sight(), HitApplier::canHit);
        return near.stream().filter(player -> player.getUniqueId().equals(wanted)).findFirst()
                .orElseGet(() -> near.stream().min(Comparator.comparingDouble(player -> player.getLocation().distanceSquared(own))).orElse(null));
    }

    /** Starts a skill now, whatever its cooldown says. */
    public boolean start(SkillSpec skill) {
        if (state != State.FIGHT && state != State.CAST) {
            return false;
        }
        if (preview && tick < PREVIEW_WAIT) {
            waiting = skill;
            return true;
        }
        endCast();
        picker.used(skill, tick);
        state = State.CAST;
        touched = 0;
        body.stand();
        Location origin = body.location();
        Facing facing = Facing.ofYaw(body.mob().getBodyYaw());
        if (preview && skill.phase() > 1) {
            look(true);
        }
        body.puppet().secondPhase(phase > 1 || preview && skill.phase() > 1);
        body.puppet().play(skill.clip(), false);
        cast = new Cast(skill, origin, facing, rules.warning(), () -> targetSpot(origin, facing), this::land);
        return true;
    }

    /** The parts of the second form. Its clips show them too, but only the server knows how long they stay. */
    private void look(boolean second) {
        body.puppet().parts(spec.second().show(), second);
        body.puppet().parts(spec.second().hide(), !second);
    }

    private Location targetSpot(Location origin, Facing facing) {
        if (target != null && target.isOnline() && target.getWorld().equals(origin.getWorld())) {
            Location spot = target.getLocation();
            spot.setY(floorBelow(spot));
            return spot;
        }
        return origin.clone().add(facing.worldX(0, 6), 0, facing.worldZ(0, 6));
    }

    /** Warnings belong on the floor, also when the target jumps. */
    private static double floorBelow(Location spot) {
        for (int down = 0; down < 4; down++) {
            var block = spot.clone().subtract(0, down, 0).getBlock();
            if (!block.isPassable()) {
                return block.getBoundingBox().getMaxY();
            }
        }
        return spot.getY();
    }

    private void land(HitSpec hit, Location center, Facing facing) {
        if (HitApplier.heals(hit)) {
            health = Math.min(spec.health(), health + spec.health() * HEAL_SHARE);
        }
        if (!preview) {
            touched += hits.apply(body.mob(), hit, center, facing);
        }
    }

    private void tickCast() {
        body.stand();
        cast.gathering().filter(charge -> tick % 3 == 0).ifPresent(charge -> body.gather(charge, HitApplier.particle(charge.particle())));
        if (!cast.tick()) {
            endCast();
            state = State.FIGHT;
            nextSkillAt = tick + Cast.ticks(phase > 1 ? rules.secondPause() : rules.firstPause());
            if (touched > 0 && body.puppet().has(TAUNT_CLIP) && ThreadLocalRandom.current().nextDouble() < TAUNT_CHANCE) {
                enter(State.TAUNT, TAUNT_CLIP, false);
            }
        }
    }

    private void endCast() {
        if (cast != null) {
            cast.cancel();
            cast = null;
        }
    }

    // ------------------------------------------------------------------ being hurt

    /** Takes damage after armour. The hidden golem keeps its own health, so nothing can kill it past the death clip. */
    public void hurt(double amount, Player attacker) {
        if (invulnerable() || amount <= 0) {
            return;
        }
        health -= amount;
        body.flash();
        if (attacker != null) {
            wanted = attacker.getUniqueId();
        }
        if (health <= 0) {
            die();
        } else if (phase == 1 && health <= spec.health() * spec.second().at()) {
            changePhase();
        } else if (state == State.FIGHT && tick - hurtAt > HURT_PAUSE) {
            hurtAt = tick;
            body.puppet().play("hurt", false);
        }
    }

    public boolean invulnerable() {
        return preview || state == State.ENTER || state == State.CHANGE || state == State.DYING;
    }

    private void changePhase() {
        phase = 2;
        body.puppet().secondPhase(true);
        body.puppet().parts(spec.second().show(), true);                          // they grow within the clip
        enter(State.CHANGE, body.puppet().has(spec.second().clip()) ? spec.second().clip() : "phase2", false);
        body.location().getNearbyPlayers(6).forEach(player -> {
            Location at = player.getLocation();
            player.setVelocity(at.toVector().subtract(body.location().toVector()).setY(0).normalize().multiply(1.1).setY(0.4));
        });
    }

    private void die() {
        health = 0;
        bar.update(0, body.location().getNearbyPlayers(rules.sight()));
        enter(State.DYING, "death", true);
        stateTicks += LIE_DOWN;
        body.mob().setAI(false);
        body.mob().setCollidable(false);
    }

    private void enter(State next, String clip, boolean hold) {
        endCast();
        state = next;
        stateTicks = body.puppet().ticks(clip);
        if (stateTicks > 0) {
            body.puppet().play(clip, hold);
        }
        body.stand();
    }

    private void leave() {
        Location place = body.location();
        place.getWorld().spawnParticle(Particle.CLOUD, place.clone().add(0, 0.8, 0), 60, 1.6, 0.5, 1.6, 0.04);
        remove();
        rules.loot().drop(place.add(0, 0.5, 0));
    }

    /** Takes everything out of the world. Safe to call more than once. */
    public void remove() {
        endCast();
        bar.hide();
        body.remove();
    }
}
