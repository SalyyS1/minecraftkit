package io.github.salyys1.seasons.common.fx;

import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.entity.BlockDisplay;
import org.bukkit.util.Vector;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/** A crescent of thin block displays: the sweep of a blade that vanilla particles cannot draw. */
public final class SlashEffects {
    private static final int SEGMENTS = 18;

    private final DisplaySpawner stage;

    public SlashEffects(DisplaySpawner stage) {
        this.stage = stage;
    }

    /**
     * @param center middle of the circle the blade follows, normally chest height of the attacker
     * @param degrees length of the arc
     * @param tilt roll of the swing: 0 is level, 60 is a steep diagonal cut, negative mirrors it
     */
    public void drawArc(Location center, Vector facing, double radius, double degrees, double tilt, Material core, Material edge) {
        Vector forward = ShapeMath.flatten(facing);
        Quaternionf plane = new Quaternionf()
                .rotateY((float) Math.atan2(forward.getX(), forward.getZ()))
                .rotateZ((float) Math.toRadians(tilt));
        double step = Math.toRadians(degrees) / SEGMENTS;
        for (int i = 0; i < SEGMENTS; i++) {
            double angle = -Math.toRadians(degrees) / 2 + step * (i + 0.5);
            // Widest in the middle, a point at both ends.
            double width = Math.sin(Math.PI * (i + 0.5) / SEGMENTS) * radius * 0.28;
            int start = 1 + i / 5;
            drawSegment(center, plane, angle, radius, step * radius * 1.15, width, core, start);
            drawSegment(center, plane, angle, radius + width * 0.55, step * radius * 1.25, width * 0.3, edge, start);
        }
    }

    private void drawSegment(
            Location center, Quaternionf plane, double angle, double radius, double length, double width,
            Material material, int start) {
        Vector3f offset = new Vector3f((float) (Math.sin(angle) * radius), 0, (float) (Math.cos(angle) * radius));
        Quaternionf turn = new Quaternionf(plane).rotateY((float) angle);
        DisplayPose shown = new DisplayPose(offset.rotate(plane), turn, new Vector3f((float) length, 0.05f, (float) width));
        DisplayPose hidden = shown.scaled(length, 0.01, 0.01);
        BlockDisplay display = stage.spawnBlock(center, material, hidden, start + 8);
        stage.moveTo(display, start, 2, shown);
        stage.moveTo(display, start + 3, 4, hidden);
    }
}
