package com.salyvn.mckit.eyes;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.PriorityQueue;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.tags.FluidTags;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.DoorBlock;
import net.minecraft.world.level.block.FenceGateBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;

/**
 * Where somebody can stand and step in the blocks the client knows, and the search for a way over them.
 * `naive`: walls nobody can see (barriers) count as free, because a person does not know of them until he runs into one.
 */
record Ground(ClientLevel level, boolean naive) {
    private record Node(BlockPos at, double cost, double guess) {
    }

    /** A way to the place that is nearest to the goal. `exact`: it is the goal itself. */
    record Path(List<BlockPos> steps, boolean exact, double cost) {
    }

    /** Why a step straight to one side cannot be done: a word for it and the block, when it is one. */
    record Obstacle(String what, BlockPos by) {
    }

    /** With `wanted` the search also remembers the reachable place that lies nearest to that point, for goals one cannot stand on. */
    Path search(BlockPos start, BlockPos end, int most, Vec3 wanted) {
        Map<BlockPos, BlockPos> from = new HashMap<>();
        Map<BlockPos, Double> costs = new HashMap<>();
        PriorityQueue<Node> open = new PriorityQueue<>((a, b) -> Double.compare(a.cost + a.guess, b.cost + b.guess));
        open.add(new Node(start, 0, far(start, end)));
        costs.put(start, 0.0);
        BlockPos nearest = start;
        double gap = Double.MAX_VALUE;
        for (int count = 0; !open.isEmpty() && count < most; count++) {
            Node node = open.poll();
            if (node.at.equals(end)) {
                return new Path(trace(from, end), true, node.cost);
            }
            if (node.cost > costs.get(node.at)) {
                continue;
            }
            if (wanted != null) {
                double now = Vec3.atBottomCenterOf(node.at).distanceTo(wanted);
                if (now < gap - 0.01) {
                    gap = now;
                    nearest = node.at;
                }
            }
            for (int dx = -1; dx <= 1; dx++) {
                for (int dz = -1; dz <= 1; dz++) {
                    BlockPos next = dx == 0 && dz == 0 ? null : neighbour(node.at, dx, dz);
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
        return new Path(trace(from, nearest), false, costs.get(nearest));
    }

    private static List<BlockPos> trace(Map<BlockPos, BlockPos> from, BlockPos end) {
        List<BlockPos> steps = new ArrayList<>();
        for (BlockPos at = end; at != null; at = from.get(at)) {
            steps.add(at);
        }
        Collections.reverse(steps);
        return steps;
    }

    private static double far(BlockPos a, BlockPos b) {
        return Math.hypot(a.getX() - b.getX(), a.getZ() - b.getZ()) + Math.abs(a.getY() - b.getY()) * 0.5;
    }

    /** The block to stand in after one step, or null. */
    BlockPos neighbour(BlockPos at, int dx, int dz) {
        double floor = at.getY() + height(at);
        if (dx != 0 && dz != 0) {                               // a corner is cut only where both sides are free
            for (BlockPos side : new BlockPos[] {at.offset(dx, 0, 0), at.offset(0, 0, dz)}) {
                if (!free(side) || !free(side.above()) || Double.isNaN(height(side))) {
                    return null;
                }
            }
        }
        for (int dy = 1; dy >= -3; dy--) {
            BlockPos next = at.offset(dx, dy, dz);
            double height = height(next);
            if (!Double.isNaN(height)) {
                double rise = next.getY() + height - floor;
                if (rise > 1.2 || rise > 0.6 && !free(at.above(2))) {
                    return null;
                }
                for (int up = 1; up <= -dy; up++) {             // room to fall through
                    if (!free(next.above(up + 1))) {
                        return null;
                    }
                }
                return dx != 0 && dz != 0 && Math.abs(rise) > 0.6 ? null : next;
            }
            if (dy <= 0 && !free(next)) {
                return null;
            }
        }
        return null;
    }

    Obstacle obstacle(BlockPos at, int dx, int dz) {
        BlockPos feet = at.offset(dx, 0, dz);
        if (!level.isLoaded(feet)) {
            return new Obstacle("not loaded", null);
        }
        for (BlockPos one : new BlockPos[] {feet, feet.above()}) {
            BlockState state = level.getBlockState(one);
            if (hurts(state)) {
                return new Obstacle(danger(state), one);
            }
            if (!state.getCollisionShape(level, one).isEmpty()) {
                boolean low = one == feet && free(feet.above()) && free(feet.above(2));
                return new Obstacle(Sight.unseen(state) ? "something invisible" : state.getBlock() instanceof DoorBlock ? "door" : state.getBlock() instanceof FenceGateBlock ? "gate" : low ? "too high" : "wall", one);
            }
        }
        for (int down = 1; down <= 4; down++) {
            BlockPos below = feet.below(down);
            BlockState state = level.getBlockState(below);
            if (hurts(state)) {
                return new Obstacle(danger(state), below);
            }
            if (!state.getCollisionShape(level, below).isEmpty()) {
                return down > 3 ? new Obstacle("hole", null) : new Obstacle("wall", below);
            }
        }
        return new Obstacle("hole", null);
    }

    /** The first block below that catches a falling player, or water or lava; null when there is none down to the end of the world. */
    BlockPos landing(BlockPos at) {
        BlockPos.MutableBlockPos down = at.mutable();
        while (down.getY() >= level.getMinY()) {
            BlockState state = level.getBlockState(down);
            if (!state.getCollisionShape(level, down).isEmpty() || !state.getFluidState().isEmpty()) {
                return down.immutable();
            }
            down.move(Direction.DOWN);
        }
        return null;
    }

    /** How many blocks somebody falls from here; null when nothing catches him. */
    Integer depth(BlockPos at) {
        BlockPos floor = landing(at);
        return floor == null ? null : Math.max(0, at.getY() - floor.getY() - 1);
    }

    BlockPos foot(BlockPos at, int depth) {
        for (int down = 0; down <= depth; down++) {
            for (int side : down == 0 ? new int[] {0} : new int[] {-down, down}) {
                if (!Double.isNaN(height(at.above(side)))) {
                    return at.above(side);
                }
            }
        }
        return null;
    }

    boolean free(BlockPos at) {
        BlockState state = level.getBlockState(at);
        return (state.getCollisionShape(level, at).isEmpty() || naive && Sight.unseen(state)) && !hurts(state);
    }

    static boolean hurts(BlockState state) {
        return state.getFluidState().is(FluidTags.LAVA) || state.is(Blocks.FIRE) || state.is(Blocks.SOUL_FIRE) || state.is(Blocks.SWEET_BERRY_BUSH) || state.is(Blocks.COBWEB)
            || state.is(Blocks.CACTUS) || state.is(Blocks.MAGMA_BLOCK) || state.is(Blocks.POWDER_SNOW) || state.is(Blocks.WITHER_ROSE);
    }

    static String danger(BlockState state) {
        return state.getFluidState().is(FluidTags.LAVA) ? "lava" : state.is(Blocks.FIRE) || state.is(Blocks.SOUL_FIRE) ? "fire" : BuiltInRegistries.BLOCK.getKey(state.getBlock()).getPath().replace('_', ' ');
    }

    /** How high above the lower edge of this block the feet stand (0 on a full block, 0.5 on a slab), or NaN where nobody can stand. */
    double height(BlockPos at) {
        if (!level.isLoaded(at) || !free(at.above())) {
            return Double.NaN;
        }
        BlockState state = level.getBlockState(at);
        double own = naive && Sight.unseen(state) ? Double.NEGATIVE_INFINITY : state.getCollisionShape(level, at).max(Direction.Axis.Y);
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
