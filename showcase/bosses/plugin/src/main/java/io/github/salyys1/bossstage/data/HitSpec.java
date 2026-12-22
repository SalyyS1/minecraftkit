package io.github.salyys1.bossstage.data;

import io.github.salyys1.bossstage.shape.Shape;

/**
 * One moment of a skill that touches the world.
 *
 * @param at seconds after the clip started
 * @param shape where it lands, measured from the boss and its facing; TARGET is measured from the player
 * @param radius blocks, for circle, ring, cone and target
 * @param width whole width of a lane, or thickness of a ring, in blocks
 * @param length of a lane in blocks
 * @param angle whole opening of a cone in degrees
 * @param push blocks per tick away from the centre; negative pulls
 * @param lift blocks per tick upwards
 */
public record HitSpec(double at, Shape shape, double radius, double width, double length, double angle, double damage,
        double push, double lift, Effect effect, String particle, String sound) {

    /** Two hits that cover the same floor share one warning. */
    public boolean sameArea(HitSpec other) {
        return shape == other.shape && shape != Shape.TARGET && radius == other.radius && width == other.width
                && length == other.length && angle == other.angle;
    }
}
