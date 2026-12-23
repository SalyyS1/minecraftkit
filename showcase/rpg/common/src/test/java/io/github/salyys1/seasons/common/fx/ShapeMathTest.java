package io.github.salyys1.seasons.common.fx;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.bukkit.util.Vector;
import org.junit.jupiter.api.Test;

class ShapeMathTest {
    private static final Vector SOUTH = new Vector(0, 0, 1);

    @Test
    void coneHitsInFrontAndMissesBehind() {
        assertTrue(ShapeMath.inCone(new Vector(0, 0, 4), SOUTH, 5, 90));
        assertTrue(ShapeMath.inCone(new Vector(2, 0, 2.1), SOUTH, 5, 90), "just inside 45 degrees");
        assertFalse(ShapeMath.inCone(new Vector(2, 0, 1.9), SOUTH, 5, 90), "just outside 45 degrees");
        assertFalse(ShapeMath.inCone(new Vector(0, 0, -4), SOUTH, 5, 90));
        assertFalse(ShapeMath.inCone(new Vector(0, 0, 6), SOUTH, 5, 90), "out of range");
    }

    @Test
    void coneHitsATargetInsideTheAttacker() {
        assertTrue(ShapeMath.inCone(new Vector(0, 0, 0), SOUTH, 5, 90));
    }

    @Test
    void laneIsARectangleInFront() {
        assertTrue(ShapeMath.inLane(new Vector(1, 0, 9), SOUTH, 10, 2));
        assertFalse(ShapeMath.inLane(new Vector(1.1, 0, 9), SOUTH, 10, 2));
        assertFalse(ShapeMath.inLane(new Vector(0, 0, -0.1), SOUTH, 10, 2));
        assertFalse(ShapeMath.inLane(new Vector(0, 0, 10.1), SOUTH, 10, 2));
    }

    @Test
    void heightIsIgnored() {
        assertTrue(ShapeMath.inCircle(new Vector(1, 50, 0), 2));
        assertTrue(ShapeMath.inLane(new Vector(0, 50, 5), new Vector(0, 0.9, 0.1), 10, 2));
    }

    @Test
    void lookingStraightUpStillHasADirection() {
        assertEquals(SOUTH, ShapeMath.flatten(new Vector(0, 1, 0)));
    }

    @Test
    void ringPointsLieOnTheCircle() {
        assertEquals(8, ShapeMath.getRing(3, 8).size());
        ShapeMath.getRing(3, 8).forEach(point -> assertEquals(3, point.length(), 1e-9));
    }
}
