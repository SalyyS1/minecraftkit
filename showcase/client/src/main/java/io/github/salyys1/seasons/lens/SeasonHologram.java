package io.github.salyys1.seasons.lens;

import java.util.List;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.entity.Display;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.entity.TextDisplay;
import org.bukkit.inventory.ItemStack;
import org.bukkit.plugin.Plugin;
import org.bukkit.util.Transformation;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/**
 * A title and a turning icon that one player sees.
 *
 * <p>These are real display entities, hidden from everybody except the viewer. The server tracks them,
 * so they need no packet code; in return they must be removed by us and never saved with the chunk.
 */
final class SeasonHologram {

    /** Ticks for a quarter turn. The client interpolates in between, so one update per second is enough. */
    static final int QUARTER_TURN = 20;
    private static final double MAX_DISTANCE_SQUARED = 48 * 48;

    private final TextDisplay title;
    private final ItemDisplay icon;
    private float angle;

    SeasonHologram(Plugin plugin, Player viewer, Season season) {
        Location spot = viewer.getEyeLocation();
        spot.add(spot.getDirection().setY(0).normalize().multiply(6)).setRotation(0, 0);
        title = spot.getWorld().spawn(spot, TextDisplay.class, display -> {
            prepare(display);
            display.setBillboard(Display.Billboard.CENTER);
            display.setBackgroundColor(Color.fromARGB(0xB01E1A24));
            display.setTransformation(new Transformation(new Vector3f(), new Quaternionf(), new Vector3f(0.7f), new Quaternionf()));
            display.text(Component.text(season.title(), TextColor.color(season.color()))
                    .appendNewline()
                    .append(Component.text("only you can see this", NamedTextColor.GRAY)));
        });
        icon = spot.getWorld().spawn(spot.clone().add(0, 0.85, 0), ItemDisplay.class, display -> {
            prepare(display);
            display.setItemStack(ItemStack.of(iconOf(season)));
            display.setTransformation(turned(0));
        });
        for (Display display : List.of(title, icon)) {
            viewer.showEntity(plugin, display);
        }
    }

    private static void prepare(Display display) {
        display.setVisibleByDefault(false);
        display.setPersistent(false);
        display.setBrightness(new Display.Brightness(15, 15));
    }

    private static Material iconOf(Season season) {
        return switch (season) {
            case SPRING -> Material.PINK_TULIP;
            case SUMMER -> Material.SUNFLOWER;
            case AUTUMN -> Material.PUMPKIN;
            case WINTER -> Material.SNOWBALL;
        };
    }

    void turn() {
        angle += (float) Math.PI / 2;
        icon.setInterpolationDelay(0);
        icon.setInterpolationDuration(QUARTER_TURN);
        icon.setTransformation(turned(angle));
    }

    private static Transformation turned(float angle) {
        return new Transformation(new Vector3f(), new Quaternionf().rotationY(angle), new Vector3f(0.5f), new Quaternionf());
    }

    boolean isOutOfReach(Player viewer) {
        return !title.isValid() || viewer.getWorld() != title.getWorld()
                || viewer.getLocation().distanceSquared(title.getLocation()) > MAX_DISTANCE_SQUARED;
    }

    void remove() {
        title.remove();
        icon.remove();
    }
}
