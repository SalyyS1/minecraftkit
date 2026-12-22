package com.salyvn.mckit.eyes;

import com.google.gson.JsonObject;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.concurrent.CompletableFuture;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.tags.FluidTags;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;

/**
 * Walks like a player: forward key, jump key, turned head. A search over the blocks the client knows finds a way around
 * walls, up steps of one block and down drops of three. It opens no doors, builds nothing and does not swim down.
 */
final class Walk {
    private static final int MOST_NODES = 30_000;

    private final Vec3 goal;
    private final double near;
    private final boolean sprint;
    private final CompletableFuture<String> done = new CompletableFuture<>();
    private Deque<Vec3> way = new ArrayDeque<>();
    private boolean straight;
    private int still;
    private int plans;
    private double best = Double.MAX_VALUE;
    private volatile boolean cancelled;

    private Walk(Vec3 goal, double near, boolean sprint) {
        this.goal = goal;
        this.near = near;
        this.sprint = sprint;
    }

    static JsonObject run(JsonObject args) throws Exception {
        double[] at = Json.numbers(args, "at", 2);
        String name = Json.text(args, "entity", null);
        double near = Json.number(args, "near", name == null ? 0.6 : 2.5);
        int seconds = (int) Math.min(300, Json.number(args, "timeout", 30));
        Journal.action();
        Walk walk = Eyes.call(() -> {
            LocalPlayer me = Look.player();
            if (Look.game().screen != null) {
                throw new Eyes.Refused("a screen is open, the player cannot walk. " + Look.where());
            }
            Vec3 goal;
            if (name != null) {
                var found = Look.near(64, name);
                if (found.isEmpty()) {
                    throw new Eyes.Refused("no entity \"" + name + "\" within 64 blocks");
                }
                goal = found.getFirst().position();
                BlockPos ground = foot(Look.game().level, BlockPos.containing(goal), 6);
                goal = ground == null ? goal : new Vec3(goal.x, ground.getY(), goal.z);         // a hologram floats, its reader stands
            } else if (at == null) {
                throw new Eyes.Refused("walk where? Give x y z, x z, or an entity");
            } else {
                double[] p = at.length == 2 ? new double[] {at[0], me.getY(), at[1]} : at;
                boolean block = p[0] == Math.rint(p[0]) && p[2] == Math.rint(p[2]);
                goal = new Vec3(p[0] + (block ? .5 : 0), p[1], p[2] + (block ? .5 : 0));
            }
            Walk made = new Walk(goal, near, Json.flag(args, "sprint", false));
            made.plan(me);
            Eyes.eachTick(made::step);
            return made;
        });
        try {
            walk.done.completeOnTimeout("it took longer than " + seconds + " s", seconds, java.util.concurrent.TimeUnit.SECONDS);
            String problem = walk.done.get();
            JsonObject out = Eyes.call(() -> Json.of("x", Look.player().getX(), "y", Look.player().getY(), "z", Look.player().getZ()));
            if (!problem.isEmpty()) {
                throw new Eyes.Refused("did not arrive: " + problem + ". The player is at " + out.get("x") + " " + out.get("y") + " " + out.get("z"));
            }
            return out;
        } finally {
            walk.cancelled = true;
            Eyes.call(() -> {
                walk.release();
                return null;
            });
        }
    }

    private void release() {
        var keys = Look.game().options;
        keys.keyUp.setDown(false);
        keys.keyJump.setDown(false);
        keys.keyShift.setDown(false);
        keys.keySprint.setDown(false);
    }

    private boolean finish(String problem) {
        release();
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
            return finish("the connection ended");
        }
        if (Look.game().screen != null) {
            return finish("a screen opened. " + Look.where());
        }
        Vec3 here = me.position();
        boolean flying = me.getAbilities().flying || me.isSpectator();
        double flat = Math.hypot(goal.x - here.x, goal.z - here.z);
        if (flat <= near && Math.abs(goal.y - here.y) <= (flying ? Math.max(near, 0.6) : 1.3)) {
            return finish("");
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
        } else if (++still > 40) {
            if (++plans > 3) {
                return finish(straight ? "no way was found and the straight line is blocked" : "the way is blocked");
            }
            plan(me);
            return true;
        }
        if (straight && !flying && me.onGround()) {
            double far = Math.max(0.01, Math.hypot(next.x - here.x, next.z - here.z));
            BlockPos ahead = BlockPos.containing(here.x + (next.x - here.x) / far * 1.2, here.y + 0.1, here.z + (next.z - here.z) / far * 1.2);
            if (foot(Look.game().level, ahead, 4) == null && free(Look.game().level, ahead)) {
                return finish("no way was found, and straight ahead is a deep drop");
            }
        }
        var keys = Look.game().options;
        // Turning like a person, 30 degrees per tick, keeps films from this player watchable.
        float turn = net.minecraft.util.Mth.wrapDegrees((float) Math.toDegrees(Math.atan2(-(next.x - here.x), next.z - here.z)) - me.getYRot());
        me.setYRot(me.getYRot() + net.minecraft.util.Mth.clamp(turn, -30, 30));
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

    // ------------------------------------------------------------ the search
    private record Node(BlockPos at, double cost, double guess) {
    }

    private void plan(LocalPlayer me) {
        best = Double.MAX_VALUE;
        still = 0;
        way = new ArrayDeque<>();
        straight = true;
        if (me.getAbilities().flying || me.isSpectator()) {
            return;
        }
        ClientLevel level = Look.game().level;
        BlockPos start = foot(level, me.blockPosition(), 2);
        BlockPos end = foot(level, BlockPos.containing(goal.x, goal.y + 0.01, goal.z), 4);
        if (start == null || end == null) {
            return;
        }
        Map<BlockPos, BlockPos> from = new HashMap<>();
        Map<BlockPos, Double> costs = new HashMap<>();
        PriorityQueue<Node> open = new PriorityQueue<>((a, b) -> Double.compare(a.cost + a.guess, b.cost + b.guess));
        open.add(new Node(start, 0, far(start, end)));
        costs.put(start, 0.0);
        for (int count = 0; !open.isEmpty() && count < MOST_NODES; count++) {
            Node node = open.poll();
            if (node.at.equals(end)) {
                List<Vec3> points = new ArrayList<>();
                for (BlockPos at = end; at != null; at = from.get(at)) {
                    points.add(new Vec3(at.getX() + .5, at.getY() + height(level, at), at.getZ() + .5));
                }
                Collections.reverse(points);
                points.set(points.size() - 1, new Vec3(goal.x, points.getLast().y, goal.z));
                way.addAll(points.subList(Math.min(1, points.size() - 1), points.size()));
                straight = false;
                return;
            }
            if (node.cost > costs.get(node.at)) {
                continue;
            }
            for (int dx = -1; dx <= 1; dx++) {
                for (int dz = -1; dz <= 1; dz++) {
                    BlockPos next = dx == 0 && dz == 0 ? null : neighbour(level, node.at, dx, dz);
                    if (next == null) {
                        continue;
                    }
                    double cost = node.cost + Math.hypot(dx, dz) + Math.abs(next.getY() - node.at.getY()) * 0.6 + (level.getFluidState(next).is(FluidTags.WATER) ? 3 : 0);
                    if (cost < costs.getOrDefault(next, Double.MAX_VALUE)) {
                        costs.put(next, cost);
                        from.put(next, node.at);
                        open.add(new Node(next, cost, far(next, end)));
                    }
                }
            }
        }
    }

    private static double far(BlockPos a, BlockPos b) {
        return Math.hypot(a.getX() - b.getX(), a.getZ() - b.getZ()) + Math.abs(a.getY() - b.getY()) * 0.5;
    }

    /** The block to stand in after one step, or null. */
    private static BlockPos neighbour(ClientLevel level, BlockPos at, int dx, int dz) {
        double floor = at.getY() + height(level, at);
        if (dx != 0 && dz != 0) {                               // a corner is cut only where both sides are free
            for (BlockPos side : new BlockPos[] {at.offset(dx, 0, 0), at.offset(0, 0, dz)}) {
                if (!free(level, side) || !free(level, side.above()) || Double.isNaN(height(level, side))) {
                    return null;
                }
            }
        }
        for (int dy = 1; dy >= -3; dy--) {
            BlockPos next = at.offset(dx, dy, dz);
            double height = height(level, next);
            if (!Double.isNaN(height)) {
                double rise = next.getY() + height - floor;
                if (rise > 1.2 || rise > 0.6 && !free(level, at.above(2))) {
                    return null;
                }
                for (int up = 1; up <= -dy; up++) {             // room to fall through
                    if (!free(level, next.above(up + 1))) {
                        return null;
                    }
                }
                return dx != 0 && dz != 0 && Math.abs(rise) > 0.6 ? null : next;
            }
            if (dy <= 0 && !free(level, next)) {
                return null;
            }
        }
        return null;
    }

    private static BlockPos foot(ClientLevel level, BlockPos at, int depth) {
        for (int down = 0; down <= depth; down++) {
            for (int side : down == 0 ? new int[] {0} : new int[] {-down, down}) {
                if (!Double.isNaN(height(level, at.above(side)))) {
                    return at.above(side);
                }
            }
        }
        return null;
    }

    private static boolean free(ClientLevel level, BlockPos at) {
        BlockState state = level.getBlockState(at);
        return state.getCollisionShape(level, at).isEmpty() && !hurts(state);
    }

    private static boolean hurts(BlockState state) {
        return state.getFluidState().is(FluidTags.LAVA) || state.is(Blocks.FIRE) || state.is(Blocks.SOUL_FIRE) || state.is(Blocks.SWEET_BERRY_BUSH) || state.is(Blocks.COBWEB)
            || state.is(Blocks.CACTUS) || state.is(Blocks.MAGMA_BLOCK) || state.is(Blocks.POWDER_SNOW) || state.is(Blocks.WITHER_ROSE);
    }

    /** How high above the lower edge of this block the feet stand (0 on a full block, 0.5 on a slab), or NaN where nobody can stand. */
    private static double height(ClientLevel level, BlockPos at) {
        if (!level.isLoaded(at) || !free(level, at.above())) {
            return Double.NaN;
        }
        BlockState state = level.getBlockState(at);
        double own = state.getCollisionShape(level, at).max(Direction.Axis.Y);
        if (Double.isFinite(own)) {
            return own <= 0.6 && !hurts(state) ? own : Double.NaN;
        }
        if (hurts(state)) {
            return Double.NaN;
        }
        BlockState below = level.getBlockState(at.below());
        double floor = below.getCollisionShape(level, at.below()).max(Direction.Axis.Y);
        if (Double.isFinite(floor)) {
            return floor > 0.6 && floor <= 1 && !hurts(below) ? floor - 1 : Double.NaN;
        }
        return state.getFluidState().is(FluidTags.WATER) ? 0 : Double.NaN;
    }
}
