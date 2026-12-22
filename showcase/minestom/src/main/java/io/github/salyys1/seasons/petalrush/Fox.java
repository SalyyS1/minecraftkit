package io.github.salyys1.seasons.petalrush;

import net.minestom.server.component.DataComponents;
import net.minestom.server.coordinate.Vec;
import net.minestom.server.entity.EntityCreature;
import net.minestom.server.entity.EntityType;
import net.minestom.server.entity.attribute.Attribute;

import java.util.Collection;
import java.util.Comparator;
import java.util.HashMap;
import java.util.Map;

/** Runs to the nearest blossom and eats it. A hit makes it drop some of what it has. */
final class Fox extends EntityCreature {
    private static final int GIVE_UP = 6 * Round.TICKS;

    private final Map<Blossom, Integer> tooHard = new HashMap<>();
    private Blossom target;
    private int eaten, chase, dizzy;

    Fox() {
        super(EntityType.FOX);
        getAttribute(Attribute.MOVEMENT_SPEED).setBaseValue(0.21);
        setCustomNameVisible(true);
        set(DataComponents.CUSTOM_NAME, Blossom.symbol(0));
    }

    /** One tick of thinking. Returns the blossom it eats now, or null. */
    Blossom think(Collection<Blossom> blossoms) {
        if (dizzy > 0) {
            dizzy--;
            return null;
        }
        if (target != null && target.isRemoved()) target = null;
        if (target != null && ++chase > GIVE_UP) {
            tooHard.put(target, 1);
            target = null;
        }
        if (target == null) {
            tooHard.keySet().removeIf(Blossom::isRemoved);
            target = blossoms.stream().filter(b -> !tooHard.containsKey(b)).min(Comparator.comparingDouble(b -> b.getDistanceSquared(this))).orElse(null);
            chase = 0;
            // The path is computed on another thread; the fox starts to run when it is ready.
            if (target != null) getNavigator().setPathTo(target.getPosition(), 0.8, 80, 40, null);
        }
        if (target == null || !target.ripe() || !target.within(getPosition(), 1.3)) return null;
        Blossom meal = target;
        target = null;
        eaten += meal.worth();
        set(DataComponents.CUSTOM_NAME, Blossom.symbol(eaten));
        return meal;
    }

    /** Returns how many blossoms it drops. */
    int hit(Vec push) {
        if (dizzy > 0) return 0;
        dizzy = 2 * Round.TICKS;
        target = null;
        getNavigator().reset();
        setVelocity(push);
        int lost = Math.min(5, eaten);
        eaten -= lost;
        set(DataComponents.CUSTOM_NAME, Blossom.symbol(eaten));
        return lost;
    }
}
