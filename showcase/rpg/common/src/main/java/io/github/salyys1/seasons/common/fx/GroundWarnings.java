package io.github.salyys1.seasons.common.fx;

import net.kyori.adventure.text.Component;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.entity.Display;
import org.bukkit.entity.TextDisplay;
import org.bukkit.util.Transformation;
import org.bukkit.util.Vector;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/**
 * Ground markings that say where and when a hit lands: the outline is the area, the moving part is the timer.
 * They only draw. The caller deals the damage after the same number of ticks, using {@link ShapeMath}.
 */
public final class GroundWarnings {
    private static final double HEIGHT = 0.06;
    private static final double LINE = 0.14;
    private static final int STRIPS = 13;

    private final DisplaySpawner stage;

    public GroundWarnings(DisplaySpawner stage) {
        this.stage = stage;
    }

    /** A disc whose inner ring grows until it meets the outline at the moment of impact. */
    public void drawCircle(Location center, double radius, int ticks, Material line, Color fill) {
        int segments = Math.max(16, (int) Math.round(radius * 7));
        double length = 2 * radius * Math.tan(Math.PI / segments);
        for (Vector point : ShapeMath.getRing(radius, segments)) {
            DisplayPose outer = getSegmentPose(point, length);
            stage.spawnBlock(center, line, outer, ticks);
            Display timer = stage.spawnBlock(center, line, getSegmentPose(point.clone().multiply(0.05), length * 0.05), ticks);
            stage.moveTo(timer, 1, ticks - 1, outer);
        }
        drawDisc(center, radius, ticks, fill);
    }

    /** A see-through disc on the ground, made of strips. */
    public void drawDisc(Location center, double radius, int ticks, Color fill) {
        double stripWidth = 2 * radius / STRIPS;
        for (int i = 0; i < STRIPS; i++) {
            double z = -radius + stripWidth * (i + 0.5);
            double halfChord = Math.sqrt(radius * radius - z * z);
            drawRectangle(center.clone().add(0, HEIGHT / 2, z), new Quaternionf(), 2 * halfChord, stripWidth, fill, ticks);
        }
    }

    /** A rectangle in front of {@code start}; a bar runs along it and arrives at the moment of impact. */
    public void drawLane(Location start, Vector facing, double length, double width, int ticks, Material line, Color fill) {
        Vector forward = ShapeMath.flatten(facing);
        Vector side = new Vector(forward.getZ(), 0, -forward.getX());
        for (int sign : new int[] {-1, 1}) {
            Vector middle = forward.clone().multiply(length / 2).add(side.clone().multiply(sign * width / 2));
            stage.spawnBlock(start, line, DisplayPose.at(middle.setY(HEIGHT)).facing(forward).scaled(LINE, 0.05, length), ticks);
        }
        DisplayPose near = DisplayPose.at(0, HEIGHT, 0).facing(forward).scaled(width, 0.05, LINE);
        Vector end = forward.clone().multiply(length).setY(HEIGHT);
        DisplayPose far = DisplayPose.at(end).facing(forward).scaled(width, 0.05, LINE);
        stage.spawnBlock(start, line, far, ticks);
        stage.moveTo(stage.spawnBlock(start, line, near, ticks), 1, ticks - 1, far);
        Quaternionf turn = new Quaternionf().rotateY((float) Math.atan2(forward.getX(), forward.getZ()));
        drawRectangle(start.clone().add(forward.clone().multiply(length / 2)).add(0, HEIGHT / 2, 0), turn, width, length, fill, ticks);
    }

    private static DisplayPose getSegmentPose(Vector point, double length) {
        return DisplayPose.at(point.getX(), HEIGHT, point.getZ()).facing(point).scaled(length, 0.05, LINE);
    }

    /**
     * A flat see-through rectangle, x by z blocks. Vanilla has no such entity, but the background of a text display is
     * one: for a single space it is 1/8 block wide, 1/4 block high, and starts 1/20 block left of the origin.
     */
    private void drawRectangle(Location center, Quaternionf turn, double x, double z, Color color, int ticks) {
        Vector3f scale = new Vector3f((float) (x * 8), (float) (z * 4), 1);
        Quaternionf flat = new Quaternionf(turn).rotateX((float) -Math.PI / 2);
        Vector3f toCenter = new Vector3f(-0.0125f * scale.x, -0.125f * scale.y, 0).rotate(flat);
        stage.spawn(center, TextDisplay.class, ticks, display -> {
            display.text(Component.space());
            display.setBackgroundColor(color);
            display.setBrightness(new Display.Brightness(15, 15));
            display.setTransformation(new Transformation(toCenter, flat, scale, new Quaternionf()));
        });
    }
}
