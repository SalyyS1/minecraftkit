package io.github.salyys1.seasons.common.fx;

import java.util.ArrayList;
import java.util.List;
import org.bukkit.util.Vector;

/**
 * Hit areas as plain maths on the ground plane. Drawing and hit testing use the same numbers,
 * so what a player sees is what they get hit by.
 */
public final class ShapeMath {
    private ShapeMath() {
    }

    /** Evenly spaced offsets on a flat circle. */
    public static List<Vector> getRing(double radius, int points) {
        List<Vector> result = new ArrayList<>(points);
        for (int i = 0; i < points; i++) {
            double angle = 2 * Math.PI * i / points;
            result.add(new Vector(Math.cos(angle) * radius, 0, Math.sin(angle) * radius));
        }
        return result;
    }

    /** The direction without its vertical part. Looking straight up or down gives +Z instead of NaN. */
    public static Vector flatten(Vector direction) {
        Vector flat = new Vector(direction.getX(), 0, direction.getZ());
        return flat.lengthSquared() < 1e-6 ? new Vector(0, 0, 1) : flat.normalize();
    }

    public static boolean inCircle(Vector offset, double radius) {
        return offset.getX() * offset.getX() + offset.getZ() * offset.getZ() <= radius * radius;
    }

    /** @param degrees full opening angle, for example 120 for a wide swing */
    public static boolean inCone(Vector offset, Vector facing, double range, double degrees) {
        if (!inCircle(offset, range)) {
            return false;
        }
        Vector toTarget = new Vector(offset.getX(), 0, offset.getZ());
        // Something standing inside the caster has no direction and always counts as hit.
        return toTarget.lengthSquared() < 0.25
                || toTarget.normalize().dot(flatten(facing)) >= Math.cos(Math.toRadians(degrees / 2));
    }

    /** A rectangle that starts at the origin and runs along {@code facing}. */
    public static boolean inLane(Vector offset, Vector facing, double length, double width) {
        Vector forward = flatten(facing);
        double along = offset.getX() * forward.getX() + offset.getZ() * forward.getZ();
        double across = offset.getX() * forward.getZ() - offset.getZ() * forward.getX();
        return along >= 0 && along <= length && Math.abs(across) <= width / 2;
    }
}
