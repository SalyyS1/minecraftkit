package io.github.salyys1.seasons.common.fx;

import org.bukkit.util.Transformation;
import org.bukkit.util.Vector;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/** Where a display's centre is relative to its entity, how it is turned and how big it is, in blocks. */
public record DisplayPose(Vector3f offset, Quaternionf rotation, Vector3f scale) {
    public static DisplayPose at(double x, double y, double z) {
        return new DisplayPose(new Vector3f((float) x, (float) y, (float) z), new Quaternionf(), new Vector3f(1));
    }

    public static DisplayPose at(Vector offset) {
        return at(offset.getX(), offset.getY(), offset.getZ());
    }

    public DisplayPose scaled(double x, double y, double z) {
        return new DisplayPose(offset, rotation, new Vector3f((float) x, (float) y, (float) z));
    }

    public DisplayPose scaled(double size) {
        return scaled(size, size, size);
    }

    /** Turns the +Z side towards a direction on the ground plane. */
    public DisplayPose facing(Vector direction) {
        return rotated(new Quaternionf().rotateY((float) Math.atan2(direction.getX(), direction.getZ())));
    }

    /** Applies another turn after the current one, in the display's own axes. Angles are in degrees. */
    public DisplayPose turned(double x, double y, double z) {
        return rotated(new Quaternionf(rotation).rotateXYZ(
                (float) Math.toRadians(x), (float) Math.toRadians(y), (float) Math.toRadians(z)));
    }

    public DisplayPose rotated(Quaternionf newRotation) {
        return new DisplayPose(offset, newRotation, scale);
    }

    /** Item displays are already centred on their origin. */
    Transformation forItem() {
        return new Transformation(new Vector3f(offset), rotation, scale, new Quaternionf());
    }

    /** Block displays grow from their corner, so shift them back by half their size. */
    Transformation forBlock() {
        Vector3f corner = new Vector3f(scale).mul(-0.5f).rotate(rotation).add(offset);
        return new Transformation(corner, rotation, scale, new Quaternionf());
    }
}
