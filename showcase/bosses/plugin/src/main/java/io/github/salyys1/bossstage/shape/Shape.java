package io.github.salyys1.bossstage.shape;

import io.github.salyys1.bossstage.data.HitSpec;

/** Areas on the floor. A point is given as blocks to the right of and ahead of the centre. */
public enum Shape {
    CIRCLE {
        @Override
        boolean covers(HitSpec hit, double side, double ahead, double margin) {
            return Math.hypot(side, ahead) <= hit.radius() + margin;
        }
    },
    RING {
        @Override
        boolean covers(HitSpec hit, double side, double ahead, double margin) {
            double distance = Math.hypot(side, ahead);
            return distance <= hit.radius() + margin && distance >= hit.radius() - hit.width() - margin;
        }
    },
    CONE {
        @Override
        boolean covers(HitSpec hit, double side, double ahead, double margin) {
            double distance = Math.hypot(side, ahead);
            if (distance > hit.radius() + margin) {
                return false;
            }
            // Standing on the toes of the boss is never safe.
            return distance <= NEAR || Math.toDegrees(Math.atan2(Math.abs(side), ahead)) <= hit.angle() / 2
                    || nearEdge(hit, side, ahead) <= margin;
        }

        private double nearEdge(HitSpec hit, double side, double ahead) {
            double half = Math.toRadians(hit.angle() / 2);
            double along = Math.abs(side) * Math.sin(half) + ahead * Math.cos(half);
            return along <= 0 ? Double.MAX_VALUE : Math.abs(Math.abs(side) * Math.cos(half) - ahead * Math.sin(half));
        }
    },
    LANE {
        @Override
        boolean covers(HitSpec hit, double side, double ahead, double margin) {
            return Math.abs(side) <= hit.width() / 2 + margin && ahead >= -margin && ahead <= hit.length() + margin;
        }
    },
    /** A circle around the spot where the target stood when the warning appeared. */
    TARGET {
        @Override
        boolean covers(HitSpec hit, double side, double ahead, double margin) {
            return CIRCLE.covers(hit, side, ahead, margin);
        }
    },
    /** Only the boss itself. */
    SELF {
        @Override
        boolean covers(HitSpec hit, double side, double ahead, double margin) {
            return false;
        }
    };

    private static final double NEAR = 1.2;
    /** Half the width of a player, so that a hit counts when the body touches the area. */
    public static final double BODY = 0.3;

    abstract boolean covers(HitSpec hit, double side, double ahead, double margin);

    /** Whether a floor point lies in the area of the hit. */
    public static boolean contains(HitSpec hit, double side, double ahead) {
        return hit.shape().covers(hit, side, ahead, 0);
    }

    /** Whether somebody standing at the point is touched. */
    public static boolean touches(HitSpec hit, double side, double ahead) {
        return hit.shape().covers(hit, side, ahead, BODY);
    }

    /** Farthest distance from the centre that the area can reach. */
    public static double reach(HitSpec hit) {
        return hit.shape() == LANE ? Math.hypot(hit.length(), hit.width() / 2) : hit.shape() == SELF ? 0 : hit.radius();
    }
}
