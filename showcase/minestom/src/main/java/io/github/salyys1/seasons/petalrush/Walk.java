package io.github.salyys1.seasons.petalrush;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Finds the places a player can walk to, so that no blossom ends up on a roof or inside a wall. */
final class Walk {
    /** What the search has to know about a block. */
    interface Ground {
        /** Something to stand on. */
        boolean floor(int x, int y, int z);

        /** Room for a part of the body. */
        boolean free(int x, int y, int z);
    }

    /** The block the feet are in. */
    record Cell(int x, int y, int z) {
    }

    private static final int STEP_UP = 1, STEP_DOWN = 3;
    private static final int[][] SIDES = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};

    private Walk() {
    }

    /** Every cell that can be reached from the start and lies within the radius around it. */
    static List<Cell> reachable(Ground ground, Cell start, int radius) {
        if (!stands(ground, start.x(), start.y(), start.z())) return List.of();
        Set<Cell> seen = new HashSet<>(Set.of(start));
        ArrayDeque<Cell> open = new ArrayDeque<>(seen);
        List<Cell> result = new ArrayList<>();
        while (!open.isEmpty()) {
            Cell at = open.poll();
            result.add(at);
            for (int[] side : SIDES) {
                int x = at.x() + side[0], z = at.z() + side[1];
                long dx = x - start.x(), dz = z - start.z();
                if (dx * dx + dz * dz > (long) radius * radius) continue;
                Cell next = step(ground, at, x, z);
                if (next != null && seen.add(next)) open.add(next);
            }
        }
        return result;
    }

    private static Cell step(Ground ground, Cell at, int x, int z) {
        if (ground.free(at.x(), at.y() + 2, at.z()) && stands(ground, x, at.y() + STEP_UP, z)) return new Cell(x, at.y() + STEP_UP, z);
        if (!ground.free(x, at.y(), z) || !ground.free(x, at.y() + 1, z)) return null;
        for (int y = at.y(); y >= at.y() - STEP_DOWN; y--) {
            if (!ground.free(x, y, z)) return null;
            if (stands(ground, x, y, z)) return new Cell(x, y, z);
        }
        return null;
    }

    private static boolean stands(Ground ground, int x, int y, int z) {
        return ground.floor(x, y - 1, z) && ground.free(x, y, z) && ground.free(x, y + 1, z);
    }
}
