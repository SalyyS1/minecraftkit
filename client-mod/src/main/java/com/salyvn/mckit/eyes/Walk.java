package com.salyvn.mckit.eyes;

import com.google.gson.JsonObject;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

/**
 * Walks like a player: forward key, jump key, turned head. A search over the blocks the client knows ({@link Ground}) finds a way
 * around walls, up steps of one block and down drops of three. It opens no doors, builds nothing and does not swim down.
 */
final class Walk {
    private static final int MOST_NODES = 30_000;
    /** What ends a careful walk at once: the player should look up from his feet. */
    private static final Set<String> STARTLING = Set.of("hurt", "fell", "title", "chat", "jump", "death");
    /** The walk that runs now, for the command that ends it. */
    private static volatile Walk running;

    private final Vec3 goal;
    private final double near;
    private final boolean sprint;
    private final boolean careful;
    /** Plans its way only with what a player can see. */
    private final boolean naive;
    private final CompletableFuture<String> done = new CompletableFuture<>();
    private final long eventsBefore = Events.now();
    private Deque<Vec3> way = new ArrayDeque<>();
    private boolean straight;
    private int still;
    private int plans;
    private double best = Double.MAX_VALUE;
    private volatile boolean cancelled;
    private volatile String stoppedBy = "time";
    private volatile JsonObject by;
    private double walked;
    private Vec3 last;

    private Walk(Vec3 goal, double near, boolean sprint, boolean careful, boolean naive) {
        this.goal = goal;
        this.near = near;
        this.sprint = sprint;
        this.careful = careful;
        this.naive = naive;
    }

    static JsonObject run(JsonObject args) throws Exception {
        double[] at = Json.numbers(args, "at", 2);
        String name = Json.text(args, "entity", null);
        double near = Json.number(args, "near", name == null ? 0.6 : 2.5);
        int seconds = (int) Math.min(300, Json.number(args, "timeout", 30));
        Journal.action();
        Walk walk = Eyes.call(() -> {
            LocalPlayer me = Look.player();
            if (Port.screen() != null) {
                throw new Eyes.Refused("a screen is open, the player cannot walk. " + Look.where(), Json.of("stopped_by", "window", "by", Events.window()));
            }
            Vec3 goal;
            if (name != null) {
                var found = Look.near(64, name);
                if (found.isEmpty()) {
                    throw new Eyes.Refused("no entity \"" + name + "\" within 64 blocks");
                }
                goal = found.getFirst().position();
                BlockPos foot = new Ground(Look.game().level, false).foot(BlockPos.containing(goal), 6);
                goal = foot == null ? goal : new Vec3(goal.x, foot.getY(), goal.z);         // a hologram floats, its reader stands
            } else if (at == null) {
                throw new Eyes.Refused("walk where? Give x y z, x z, or an entity");
            } else {
                double[] p = at.length == 2 ? new double[] {at[0], me.getY(), at[1]} : at;
                boolean block = p[0] == Math.rint(p[0]) && p[2] == Math.rint(p[2]);
                goal = new Vec3(p[0] + (block ? .5 : 0), p[1], p[2] + (block ? .5 : 0));
            }
            Walk made = new Walk(goal, near, Json.flag(args, "sprint", false), Json.flag(args, "careful", false), Json.flag(args, "sees", false));
            made.last = me.position();
            made.plan(me);
            Eyes.eachTick(made::step);
            running = made;
            return made;
        });
        try {
            walk.done.completeOnTimeout("it took longer than " + seconds + " s", seconds, java.util.concurrent.TimeUnit.SECONDS);
            String problem = walk.done.get();
            JsonObject out = Eyes.call(() -> Json.of("x", Look.player().getX(), "y", Look.player().getY(), "z", Look.player().getZ()));
            JsonObject why = Eyes.call(() -> Json.put(out.deepCopy(), "stopped_by", problem.isEmpty() ? "arrived" : walk.stoppedBy, "by", walk.by,
                "walked", walk.walked, "left", Look.player().position().distanceTo(walk.goal)));
            if (!problem.isEmpty()) {
                throw new Eyes.Refused("did not arrive: " + problem + ". The player is at " + out.get("x") + " " + out.get("y") + " " + out.get("z"), why);
            }
            return why;
        } finally {
            walk.cancelled = true;
            if (running == walk) {
                running = null;
            }
            Eyes.call(() -> {
                walk.release();
                return null;
            });
        }
    }

    /** Ends a running walk. False when nobody walks. Game thread. */
    static boolean halt() {
        Walk walk = running;
        if (walk == null || walk.done.isDone()) {
            return false;
        }
        walk.finish("stopped", null, "it was stopped");
        return true;
    }

    private void release() {
        var keys = Look.game().options;
        keys.keyUp.setDown(false);
        keys.keyJump.setDown(false);
        keys.keyShift.setDown(false);
        keys.keySprint.setDown(false);
    }

    private boolean finish(String kind, JsonObject cause, String problem) {
        release();
        stoppedBy = kind;
        by = cause;
        done.complete(problem);
        return false;
    }

    /** One game tick. */
    private boolean step() {
        LocalPlayer me = Look.game().player;
        if (cancelled || done.isDone()) {
            return false;
        }
        if (me == null) {
            return finish("left the server", null, "the connection ended");
        }
        if (careful) {
            for (JsonObject event : Events.since(eventsBefore, STARTLING)) {
                String kind = Json.text(event, "what", "");
                if (!kind.equals("chat") || Json.flag(event, "to_me", false)) {
                    return finish(switch (kind) {
                        case "jump" -> "moved";
                        case "chat" -> "spoken to";
                        case "death" -> "died";
                        default -> kind;
                    }, event, Events.sentence(event));
                }
            }
        }
        if (Port.screen() != null) {
            return finish(me.isDeadOrDying() ? "died" : "window", Events.window(), "a screen opened. " + Look.where());
        }
        Vec3 here = me.position();
        if (here.distanceTo(last) < 4) {
            walked += Math.hypot(here.x - last.x, here.z - last.z);
        }
        last = here;
        boolean flying = me.getAbilities().flying || me.isSpectator();
        double flat = Math.hypot(goal.x - here.x, goal.z - here.z);
        if (flat <= near && Math.abs(goal.y - here.y) <= (flying ? Math.max(near, 0.6) : 1.3)) {
            return finish("arrived", null, "");
        }
        while (!way.isEmpty() && Math.hypot(way.peek().x - here.x, way.peek().z - here.z) < 0.35 && Math.abs(way.peek().y - here.y) < 1.1 && way.size() > 1) {
            way.poll();
            best = Double.MAX_VALUE;
        }
        Vec3 next = way.isEmpty() || flying ? goal : way.peek();
        double left = here.distanceTo(next);
        if (left < best - 0.05) {
            best = left;
            still = 0;
        } else if (++still == 15 && naive && inTheWay(me, next) instanceof JsonObject wall && wall.has("invisible")) {
            return finish("blocked", wall, "the way is blocked by something invisible");
        } else if (still > (careful && straight ? 12 : 40)) {
            // The search knows the whole neighbourhood. When it found no way and the straight line ends too, a careful walker gives up at once.
            if (++plans > (careful && straight ? 0 : 3)) {
                return finish("blocked", inTheWay(me, next), straight ? "no way was found and the straight line is blocked" : "the way is blocked");
            }
            plan(me);
            return true;
        }
        if (straight && !flying && me.onGround()) {
            double far = Math.max(0.01, Math.hypot(next.x - here.x, next.z - here.z));
            BlockPos ahead = BlockPos.containing(here.x + (next.x - here.x) / far * 1.2, here.y + 0.1, here.z + (next.z - here.z) / far * 1.2);
            Ground ground = new Ground(Look.game().level, naive);
            if (ground.foot(ahead, 4) == null && ground.free(ahead)) {
                return finish("hole", Json.of("deep", ground.depth(ahead)), "no way was found, and straight ahead is a deep drop");
            }
        }
        var keys = Look.game().options;
        // Turning like a person, 30 degrees per tick, keeps films from this player watchable.
        float turn = net.minecraft.util.Mth.wrapDegrees((float) Math.toDegrees(Math.atan2(-(next.x - here.x), next.z - here.z)) - me.getYRot());
        me.setYRot(me.getYRot() + Math.clamp(turn, -30, 30));
        me.setXRot(me.getXRot() * 0.7f);
        keys.keyUp.setDown(Math.hypot(next.x - here.x, next.z - here.z) > 0.12 && Math.abs(turn) < 50);
        keys.keySprint.setDown(sprint && !flying);
        double rise = next.y - here.y;
        if (flying) {
            keys.keyJump.setDown(rise > 0.4);
            keys.keyShift.setDown(rise < -0.4);
        } else {
            boolean climb = rise > 0.6 && Math.hypot(next.x - here.x, next.z - here.z) < 1.4;
            keys.keyJump.setDown(me.onGround() && (climb || me.horizontalCollision) || me.isInWater());
        }
        return true;
    }

    /** The block or the entity the player runs into on his way to a point; null when it is not clear. */
    private static JsonObject inTheWay(LocalPlayer me, Vec3 next) {
        ClientLevel level = Look.game().level;
        double far = Math.max(0.01, Math.hypot(next.x - me.getX(), next.z - me.getZ()));
        AABB body = me.getBoundingBox().move((next.x - me.getX()) / far * 0.4, 0.05, (next.z - me.getZ()) / far * 0.4);
        BlockPos nearest = null;
        for (BlockPos at : BlockPos.betweenClosed(body)) {
            boolean hit = level.getBlockState(at).getCollisionShape(level, at).move(at.getX(), at.getY(), at.getZ()).toAabbs().stream().anyMatch(body::intersects);
            if (hit && (nearest == null || at.distToCenterSqr(me.position()) < nearest.distToCenterSqr(me.position()))) {
                nearest = at.immutable();
            }
        }
        if (nearest != null) {
            return block(level, nearest);
        }
        for (Entity entity : level.getEntities(me, body)) {
            if (entity.canBeCollidedWith(me)) {
                return Look.entity(entity);
            }
        }
        Ground ground = new Ground(level, false);
        BlockPos start = ground.foot(me.blockPosition(), 2);
        if (start == null) {
            return null;
        }
        Direction way = Direction.getApproximateNearest(next.x - me.getX(), 0, next.z - me.getZ());
        Ground.Obstacle stop = ground.neighbour(start, way.getStepX(), way.getStepZ()) == null ? ground.obstacle(start, way.getStepX(), way.getStepZ()) : null;
        return stop == null ? null : stop.by() == null ? Json.of("what", stop.what()) : Json.put(block(level, stop.by()), "what", stop.what());
    }

    static JsonObject block(ClientLevel level, BlockPos at) {
        BlockState state = level.getBlockState(at);
        return Json.of("block", BuiltInRegistries.BLOCK.getKey(state.getBlock()).getPath(), "invisible", Sight.unseen(state) ? true : null, "x", at.getX(), "y", at.getY(), "z", at.getZ());
    }

    private void plan(LocalPlayer me) {
        best = Double.MAX_VALUE;
        still = 0;
        way = new ArrayDeque<>();
        straight = true;
        if (me.getAbilities().flying || me.isSpectator()) {
            return;
        }
        Ground ground = new Ground(Look.game().level, naive);
        BlockPos start = ground.foot(me.blockPosition(), 2);
        BlockPos end = ground.foot(BlockPos.containing(goal.x, goal.y + 0.01, goal.z), 4);
        if (start == null || end == null) {
            return;
        }
        Ground.Path path = ground.search(start, end, MOST_NODES, null);
        if (!path.exact()) {
            return;
        }
        List<Vec3> points = new ArrayList<>(path.steps().stream().map(at -> new Vec3(at.getX() + .5, at.getY() + ground.height(at), at.getZ() + .5)).toList());
        points.set(points.size() - 1, new Vec3(goal.x, points.getLast().y, goal.z));
        way.addAll(points.subList(Math.min(1, points.size() - 1), points.size()));
        straight = false;
    }

}
