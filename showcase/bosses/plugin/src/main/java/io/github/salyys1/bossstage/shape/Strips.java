package io.github.salyys1.bossstage.shape;

import io.github.salyys1.bossstage.data.HitSpec;
import java.util.ArrayList;
import java.util.List;

/**
 * Cuts an area into flat rectangles that never overlap. Each becomes one see-through quad on the floor, so the whole
 * area has one even colour.
 */
public final class Strips {
    /** A rectangle in blocks: from left to right and from near to far. */
    public record Strip(double left, double right, double near, double far) {
    }

    private static final int MOST_ROWS = 26;
    private static final double FINE = 0.1;

    private Strips() {
    }

    public static List<Strip> of(HitSpec hit) {
        double reach = Shape.reach(hit);
        if (reach <= 0) {
            return List.of();
        }
        if (hit.shape() == Shape.LANE) {
            return List.of(new Strip(-hit.width() / 2, hit.width() / 2, 0, hit.length()));
        }
        double row = Math.max(0.25, 2 * reach / MOST_ROWS);
        List<Strip> strips = new ArrayList<>();
        for (double near = -reach; near < reach - 1e-6; near += row) {
            double middle = near + row / 2;
            double start = Double.NaN;
            for (double side = -reach; side <= reach + FINE; side += FINE) {
                boolean inside = Shape.contains(hit, side + FINE / 2, middle);
                if (inside && Double.isNaN(start)) {
                    start = side;
                } else if (!inside && !Double.isNaN(start)) {
                    strips.add(new Strip(start, side, near, near + row));
                    start = Double.NaN;
                }
            }
        }
        return strips;
    }
}
