package io.github.salyys1.bossstage.shape;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import io.github.salyys1.bossstage.data.Effect;
import io.github.salyys1.bossstage.data.HitSpec;
import java.util.List;
import org.junit.jupiter.api.Test;

class ShapeTest {
    private static HitSpec hit(Shape shape, double radius, double width, double length, double angle) {
        return new HitSpec(1, shape, radius, width, length, angle, 5, 0, 0, Effect.NONE, "", "");
    }

    private static final HitSpec CIRCLE = hit(Shape.CIRCLE, 5, 1, 1, 1);
    private static final HitSpec RING = hit(Shape.RING, 8, 3, 1, 1);
    private static final HitSpec CONE = hit(Shape.CONE, 10, 1, 1, 90);
    private static final HitSpec LANE = hit(Shape.LANE, 1, 4, 12, 1);

    @Test
    void circleEndsAtItsRadius() {
        assertTrue(Shape.contains(CIRCLE, 3, 4));
        assertFalse(Shape.contains(CIRCLE, 3.2, 4));
        assertTrue(Shape.touches(CIRCLE, 3.2, 4), "the body of a player still touches the edge");
    }

    @Test
    void ringHasASafeMiddle() {
        assertFalse(Shape.contains(RING, 0, 4.9));
        assertTrue(Shape.contains(RING, 0, 5.1));
        assertTrue(Shape.contains(RING, -7.9, 0));
        assertFalse(Shape.contains(RING, 8.1, 0));
    }

    @Test
    void coneOpensAhead() {
        assertTrue(Shape.contains(CONE, 0, 9));
        assertTrue(Shape.contains(CONE, 4.9, 5));
        assertFalse(Shape.contains(CONE, 5.1, 5));
        assertFalse(Shape.contains(CONE, 0, -3));
        assertTrue(Shape.contains(CONE, 0, -1), "very close is never safe");
        assertFalse(Shape.touches(CONE, 0, -3), "the edge lines do not continue behind the boss");
    }

    @Test
    void laneStartsAtTheBoss() {
        assertTrue(Shape.contains(LANE, 1.9, 11.9));
        assertFalse(Shape.contains(LANE, 2.1, 5));
        assertFalse(Shape.contains(LANE, 0, -1));
        assertFalse(Shape.contains(LANE, 0, 12.4));
    }

    @Test
    void selfTouchesNobody() {
        assertFalse(Shape.touches(hit(Shape.SELF, 5, 1, 1, 1), 0, 0));
        assertTrue(Strips.of(hit(Shape.SELF, 5, 1, 1, 1)).isEmpty());
    }

    @Test
    void facingFollowsMinecraftYaw() {
        Facing south = Facing.ofYaw(0);
        assertEquals(3, south.ahead(0, 3), 1e-9);
        assertEquals(2, south.side(-2, 0), 1e-9, "looking south, the right hand points west");
        Facing west = Facing.ofYaw(90);
        assertEquals(4, west.ahead(-4, 0), 1e-9);
        assertEquals(1, west.side(0, -1), 1e-9);
        assertEquals(-4, west.worldX(1, 4), 1e-9);
        assertEquals(-1, west.worldZ(1, 4), 1e-9);
        assertEquals(90, Facing.yawTowards(-5, 0), 1e-4);
        assertEquals(-20, Facing.turn(170, 150), 1e-4);
        assertEquals(30, Facing.turn(170, -160), 1e-4);
    }

    @Test
    void stripsCoverTheAreaOnceAndStayInside() {
        for (HitSpec hit : List.of(CIRCLE, RING, CONE, LANE)) {
            List<Strips.Strip> strips = Strips.of(hit);
            assertTrue(strips.size() <= 60, hit.shape() + " needs " + strips.size() + " quads");
            double area = strips.stream().mapToDouble(strip -> (strip.right() - strip.left()) * (strip.far() - strip.near())).sum();
            assertEquals(area(hit), area, area(hit) * 0.05, hit.shape().toString());
            for (Strips.Strip strip : strips) {
                assertTrue(Shape.contains(hit, (strip.left() + strip.right()) / 2, (strip.near() + strip.far()) / 2)
                        || hit.shape() == Shape.RING, hit.shape().toString());
            }
        }
    }

    private static double area(HitSpec hit) {
        return switch (hit.shape()) {
            case CIRCLE -> Math.PI * 25;
            case RING -> Math.PI * (64 - 25);
            case CONE -> Math.PI * 100 / 4 + Math.PI * 1.44 * 3 / 4;
            default -> 48;
        };
    }
}
