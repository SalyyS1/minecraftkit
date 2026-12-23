package io.github.salyys1.seasons.common.mob;

import io.github.salyys1.seasons.common.task.TaskScheduler;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Color;
import org.bukkit.attribute.Attribute;
import org.bukkit.entity.Display;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.TextDisplay;
import org.bukkit.util.Transformation;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/** A name and a health bar that ride on a mob. A passenger follows smoothly and needs no teleport packets. */
public final class HealthBar {
    private static final int CELLS = 20;
    private static final TextColor EMPTY = TextColor.color(0x3B3542);

    private HealthBar() {
    }

    static void attach(TaskScheduler tasks, LivingEntity mob, Component name) {
        TextDisplay bar = mob.getWorld().spawn(mob.getLocation(), TextDisplay.class, display -> {
            display.setPersistent(false);
            display.setBillboard(Display.Billboard.CENTER);
            display.setBackgroundColor(Color.fromARGB(110, 0x1E, 0x1A, 0x24));
            display.setBrightness(new Display.Brightness(15, 15));
            display.setTransformation(new Transformation(
                    new Vector3f(0, 0.3f, 0), new Quaternionf(), new Vector3f(0.8f), new Quaternionf()));
        });
        mob.addPassenger(bar);
        double[] shown = {-1};
        // The loop belongs to the bar, not to the mob: it must outlive the mob by one step to remove itself.
        tasks.runTimer(bar, 2, step -> {
            if (!mob.isValid()) {
                bar.remove();
                return false;
            }
            double health = mob.getHealth();
            if (health != shown[0]) {
                shown[0] = health;
                bar.text(name.append(Component.newline()).append(render(health / maxHealth(mob), CELLS)));
            }
            return true;
        });
    }

    public static double maxHealth(LivingEntity mob) {
        var attribute = mob.getAttribute(Attribute.MAX_HEALTH);
        return attribute == null ? mob.getHealth() : attribute.getValue();
    }

    /** Green, then yellow, then red. A living mob always shows at least one cell. */
    public static Component render(double fraction, int cells) {
        int filled = Math.clamp((long) Math.ceil(fraction * cells), 0, cells);
        TextColor color = fraction > 0.6 ? TextColor.color(0x7FB069)
                : fraction > 0.3 ? TextColor.color(0xF2B134) : NamedTextColor.RED;
        return Component.text("|".repeat(filled), color).append(Component.text("|".repeat(cells - filled), EMPTY));
    }
}
