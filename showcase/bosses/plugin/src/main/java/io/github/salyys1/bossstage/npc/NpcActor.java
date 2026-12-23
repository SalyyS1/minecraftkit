package io.github.salyys1.bossstage.npc;

import io.github.salyys1.bossstage.data.ClipNames;
import io.github.salyys1.bossstage.model.Puppet;
import java.util.function.UnaryOperator;
import kr.toxicity.model.api.BetterModel;
import kr.toxicity.model.api.bukkit.platform.BukkitAdapter;
import kr.toxicity.model.api.tracker.DummyTracker;
import kr.toxicity.model.api.tracker.TrackerModifier;
import org.bukkit.Location;
import org.bukkit.entity.Player;

/**
 * A character that works on its own and greets players. It is only a model: no mob, no hitbox. So nothing tells
 * BetterModel who can see it, and this class shows and hides it by distance.
 */
public final class NpcActor {
    private static final double SHOW = 48;
    private static final double HIDE = 60;

    private final String model;
    private final Location place;
    private final double greetDistance;
    private final int greetPause;
    private final DummyTracker tracker;
    private final Puppet puppet;
    private final UnaryOperator<String> clips;
    private long tick;
    private long greetAt;
    private boolean visited;

    /** @param clips gives the clip that config.yml names for a job (work, greet, special), or null */
    public NpcActor(String model, Location place, double greetDistance, double greetPause, UnaryOperator<String> clips) {
        var renderer = BetterModel.modelOrNull(model);
        if (renderer == null) {
            throw new IllegalStateException("BetterModel has not loaded the model " + model);
        }
        this.model = model;
        this.clips = clips;
        this.place = place.clone();
        this.greetDistance = greetDistance;
        this.greetPause = (int) Math.round(greetPause * 20);
        this.place.setPitch(0);
        tracker = renderer.create(BukkitAdapter.adapt(this.place), TrackerModifier.builder().sightTrace(false).build());
        puppet = new Puppet(tracker, "");
        puppet.loop(puppet.has(clip("work")) ? clip("work") : "idle", () -> 1);
    }

    public String model() {
        return model;
    }

    public Location location() {
        return place.clone();
    }

    public void tick() {
        if (++tick % 5 != 0) {
            return;
        }
        showAndHide();
        boolean near = !place.getNearbyPlayers(greetDistance).isEmpty();
        if (near && !visited && tick >= greetAt && puppet.has(clip("greet"))) {
            greetAt = tick + greetPause;
            puppet.play(clip("greet"), false);
        }
        visited = near;
    }

    private void showAndHide() {
        for (Player player : place.getWorld().getPlayers()) {
            boolean shown = tracker.isSpawned(player.getUniqueId());
            double distance = player.getLocation().distance(place);
            if (!shown && distance < SHOW) {
                tracker.spawn(BukkitAdapter.adapt(player));
            } else if (shown && distance > HIDE) {
                tracker.remove(BukkitAdapter.adapt(player));
            }
        }
    }

    private String clip(String job) {
        return ClipNames.job(job, clips.apply(job), puppet::has);
    }

    /** Plays any clip of the model once. "greet" and "special" find the clip that has this job. */
    public boolean play(String clipOrJob) {
        String clip = puppet.has(clipOrJob) ? clipOrJob : clip(clipOrJob);
        if (!puppet.has(clip)) {
            return false;
        }
        puppet.play(clip, false);
        return true;
    }

    public void remove() {
        tracker.close();
    }
}
