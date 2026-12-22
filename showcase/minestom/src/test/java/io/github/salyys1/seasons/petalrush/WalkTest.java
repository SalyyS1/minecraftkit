package io.github.salyys1.seasons.petalrush;

import io.github.salyys1.seasons.petalrush.Walk.Cell;
import org.junit.jupiter.api.Test;

import java.util.HashSet;
import java.util.List;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

class WalkTest {
    /** Side view of a corridor, one block deep; # is solid. The bottom row is y 0. */
    private static List<Cell> walk(String... rows) {
        Set<Cell> solid = new HashSet<>();
        Cell start = null;
        for (int row = 0; row < rows.length; row++) {
            for (int x = 0; x < rows[row].length(); x++) {
                Cell at = new Cell(x, rows.length - 1 - row, 0);
                if (rows[row].charAt(x) == '#') solid.add(at);
                if (rows[row].charAt(x) == 'S') start = at;
            }
        }
        return Walk.reachable(new Walk.Ground() {
            public boolean floor(int x, int y, int z) {
                return solid.contains(new Cell(x, y, z));
            }

            public boolean free(int x, int y, int z) {
                return !solid.contains(new Cell(x, y, z));
            }
        }, start, 50);
    }

    @Test
    void climbsOneBlockButNotTwo() {
        assertTrue(walk("....", "S.#.", "####").contains(new Cell(2, 2, 0)));
        assertFalse(walk("....", "..#.", "S.#.", "####").contains(new Cell(2, 3, 0)));
    }

    @Test
    void needsHeadroom() {
        assertFalse(walk("..##", "S...", "####").contains(new Cell(2, 1, 0)));
    }

    @Test
    void dropsThreeBlocksButNotFour() {
        assertTrue(walk("S...", "#...", "#...", "#...", "####").contains(new Cell(1, 1, 0)));
        assertEquals(1, walk("S...", "#...", "#...", "#...", "#...", "####").size());
    }

    @Test
    void staysInsideTheRadius() {
        List<Cell> cells = Walk.reachable(new Walk.Ground() {
            public boolean floor(int x, int y, int z) {
                return y == 0;
            }

            public boolean free(int x, int y, int z) {
                return y > 0;
            }
        }, new Cell(0, 1, 0), 10);
        assertTrue(cells.size() > 300 && cells.stream().allMatch(c -> c.x() * c.x() + c.z() * c.z() <= 100));
    }
}
