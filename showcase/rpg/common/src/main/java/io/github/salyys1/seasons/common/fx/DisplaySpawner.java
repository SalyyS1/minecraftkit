package io.github.salyys1.seasons.common.fx;

import io.github.salyys1.seasons.common.task.TaskScheduler;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Consumer;
import net.kyori.adventure.text.Component;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.entity.BlockDisplay;
import org.bukkit.entity.Display;
import org.bukkit.entity.Entity;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.TextDisplay;
import org.bukkit.inventory.ItemStack;
import org.joml.Vector3f;

/**
 * Spawns the short-lived display entities that all effects are made of.
 *
 * <p>Each prop is non-persistent, removes itself after its lifetime, and is removed by {@link #clear()} when the plugin
 * stops. An effect therefore cannot leave anything in the world, whatever interrupts it.
 */
public final class DisplaySpawner {
    private static final Display.Brightness FULL_BRIGHT = new Display.Brightness(15, 15);

    private final TaskScheduler tasks;
    private final Set<Entity> live = ConcurrentHashMap.newKeySet();

    public DisplaySpawner(TaskScheduler tasks) {
        this.tasks = tasks;
    }

    public BlockDisplay spawnBlock(Location at, Material material, DisplayPose pose, int lifeTicks) {
        return spawn(at, BlockDisplay.class, lifeTicks, display -> {
            display.setBlock(material.createBlockData());
            display.setTransformation(pose.forBlock());
            display.setBrightness(FULL_BRIGHT);
        });
    }

    public ItemDisplay spawnItem(Location at, ItemStack item, DisplayPose pose, int lifeTicks) {
        return spawn(at, ItemDisplay.class, lifeTicks, display -> {
            display.setItemStack(item);
            display.setTransformation(pose.forItem());
            display.setBrightness(FULL_BRIGHT);
        });
    }

    public TextDisplay spawnText(Location at, Component text, DisplayPose pose, int lifeTicks) {
        return spawn(at, TextDisplay.class, lifeTicks, display -> {
            display.text(text);
            display.setTransformation(pose.forItem());
            display.setBillboard(Display.Billboard.CENTER);
            display.setBackgroundColor(Color.fromARGB(0));
            display.setBrightness(FULL_BRIGHT);
        });
    }

    /**
     * Lets the client glide the display to a new pose. The server sends one packet, however long the move takes.
     *
     * @param delay ticks to wait first; at least 1, because a client ignores a move in the tick of the spawn
     */
    public void moveTo(Display display, int delay, int duration, DisplayPose pose) {
        tasks.runLater(display, delay, () -> {
            display.setInterpolationDelay(0);
            display.setInterpolationDuration(duration);
            display.setTransformation(display instanceof BlockDisplay ? pose.forBlock() : pose.forItem());
        });
    }

    /** A block that grows out of the ground, stays, and sinks back. */
    public void growBlock(Location at, Material material, DisplayPose grown, int growTicks, int stayTicks) {
        DisplayPose seed = new DisplayPose(new Vector3f(grown.offset()).mul(1, 0, 1), grown.rotation(), new Vector3f(0.01f));
        BlockDisplay plant = spawnBlock(at, material, seed, growTicks + stayTicks + 8);
        moveTo(plant, 1, growTicks, grown);
        moveTo(plant, 1 + growTicks + stayTicks, 6, seed);
    }

    /** Removes every prop now. */
    public void clear() {
        live.forEach(Entity::remove);
        live.clear();
    }

    <T extends Display> T spawn(Location at, Class<T> type, int lifeTicks, Consumer<T> setup) {
        Location upright = at.clone();
        // A display inherits the yaw and pitch of its location, which would turn every pose.
        upright.setRotation(0, 0);
        T display = at.getWorld().spawn(upright, type, created -> {
            created.setPersistent(false);
            setup.accept(created);
        });
        live.add(display);
        tasks.runLater(display, lifeTicks, () -> {
            live.remove(display);
            display.remove();
        });
        return display;
    }
}
