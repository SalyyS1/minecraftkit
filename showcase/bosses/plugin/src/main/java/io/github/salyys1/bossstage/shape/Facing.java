package io.github.salyys1.bossstage.shape;

/** Turns world offsets into "to the right" and "ahead" of somebody who looks along a Minecraft yaw, and back. */
public record Facing(double forwardX, double forwardZ) {
    public static Facing ofYaw(double yaw) {
        double angle = Math.toRadians(yaw);
        return new Facing(-Math.sin(angle), Math.cos(angle));
    }

    public double rightX() {
        return -forwardZ;
    }

    public double rightZ() {
        return forwardX;
    }

    public double side(double dx, double dz) {
        return dx * rightX() + dz * rightZ();
    }

    public double ahead(double dx, double dz) {
        return dx * forwardX + dz * forwardZ;
    }

    public double worldX(double side, double ahead) {
        return rightX() * side + forwardX * ahead;
    }

    public double worldZ(double side, double ahead) {
        return rightZ() * side + forwardZ * ahead;
    }

    /** Yaw that looks from the origin at an offset. */
    public static float yawTowards(double dx, double dz) {
        return (float) Math.toDegrees(Math.atan2(-dx, dz));
    }

    /** Shortest signed turn in degrees from one yaw to another. */
    public static float turn(float from, float to) {
        float difference = (to - from) % 360;
        return difference > 180 ? difference - 360 : difference < -180 ? difference + 360 : difference;
    }
}
