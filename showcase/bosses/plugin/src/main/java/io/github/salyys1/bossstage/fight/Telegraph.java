package io.github.salyys1.bossstage.fight;

import io.github.salyys1.bossstage.data.HitSpec;
import io.github.salyys1.bossstage.shape.Facing;
import io.github.salyys1.bossstage.shape.Strips;
import io.github.salyys1.bossstage.shape.Strips.Strip;
import java.util.ArrayList;
import java.util.List;
import net.kyori.adventure.text.Component;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.entity.Display;
import org.bukkit.entity.TextDisplay;
import org.joml.Matrix4f;
import org.joml.Vector3f;

/**
 * Warning on the floor made of text displays that contain one space: their background is a plain coloured rectangle, so
 * no resource pack is needed. The colour runs from pale orange to strong red until the hit lands.
 */
final class Telegraph {
    private static final Color SOON = Color.fromARGB(60, 255, 170, 40);
    private static final Color NOW = Color.fromARGB(135, 255, 40, 22);
    /** Moves and stretches the background of a single space to the square from (0, 0) to (1, 1). */
    private static final Matrix4f UNIT = new Matrix4f().translate(0.4f, 0, 0).scale(8, 4, 1);
    private static final float ABOVE_FLOOR = 0.07f;

    private final List<TextDisplay> quads = new ArrayList<>();
    private final int ticks;
    private boolean warming;

    Telegraph(Location center, Facing facing, HitSpec hit, int ticks) {
        this.ticks = Math.max(1, ticks);
        Location spot = center.clone();
        spot.setYaw(0);
        spot.setPitch(0);
        for (Strip strip : Strips.of(hit)) {
            quads.add(spot.getWorld().spawn(spot, TextDisplay.class, quad -> {
                quad.setPersistent(false);
                quad.text(Component.text(" "));
                quad.setBackgroundColor(SOON);
                quad.setBrightness(new Display.Brightness(15, 15));
                quad.setViewRange(1.5f);
                quad.setTransformationMatrix(place(strip, facing));
            }));
        }
    }

    private static Matrix4f place(Strip strip, Facing facing) {
        float wide = (float) (strip.right() - strip.left());
        float deep = (float) (strip.far() - strip.near());
        Vector3f right = new Vector3f((float) facing.rightX() * wide, 0, (float) facing.rightZ() * wide);
        Vector3f ahead = new Vector3f((float) facing.forwardX() * deep, 0, (float) facing.forwardZ() * deep);
        float x = (float) facing.worldX(strip.left(), strip.near());
        float z = (float) facing.worldZ(strip.left(), strip.near());
        return new Matrix4f(
                right.x, right.y, right.z, 0,
                ahead.x, ahead.y, ahead.z, 0,
                0, 1, 0, 0,
                x, ABOVE_FLOOR, z, 1).mul(UNIT);
    }

    /** Starts the colour change. Clients need one tick to know the quad before they can blend it. */
    void tick() {
        if (warming) {
            return;
        }
        warming = true;
        for (TextDisplay quad : quads) {
            quad.setInterpolationDelay(0);
            quad.setInterpolationDuration(ticks);
            quad.setBackgroundColor(NOW);
        }
    }

    void remove() {
        quads.forEach(TextDisplay::remove);
        quads.clear();
    }
}
