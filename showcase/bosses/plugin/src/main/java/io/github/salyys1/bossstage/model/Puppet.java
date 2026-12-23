package io.github.salyys1.bossstage.model;

import io.github.salyys1.bossstage.data.ClipNames;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import java.util.function.DoubleSupplier;
import java.util.stream.Collectors;
import kr.toxicity.model.api.animation.AnimationIterator;
import kr.toxicity.model.api.animation.AnimationModifier;
import kr.toxicity.model.api.bone.RenderedBone;
import kr.toxicity.model.api.tracker.Tracker;
import kr.toxicity.model.api.tracker.TrackerUpdateAction;
import org.joml.Vector3f;

/**
 * Plays clips on a BetterModel tracker: one loop underneath, one action on top. In the second phase a clip such as
 * "walk_rage" replaces "walk" when the model has it.
 *
 * <p>BetterModel shows the clip that was started last. So a new loop waits until the action is over. BetterModel also
 * starts clips named idle, walk and spawn by itself when the first player sees a model; they would cover ours, so the
 * first task of the tracker stops them and puts our clips back.
 */
public final class Puppet {
    private static final int BLEND = 4;
    private static final List<String> BUILT_IN = List.of("idle", "walk", "idle_fly", "walk_fly", "spawn");

    private final Tracker tracker;
    private final String secondPhaseWord;
    private boolean secondPhase;
    private String loop;
    private DoubleSupplier loopSpeed = () -> 1;
    private String action;
    private boolean actionHolds;
    private int actionNumber;
    /** Number of the action that ended last. Set by the thread of the tracker, which must not wait for our lock. */
    private volatile int finished;

    /** @param secondPhaseWord end of the clips of the second phase, see {@link ClipNames} */
    public Puppet(Tracker tracker, String secondPhaseWord) {
        this.secondPhaseWord = secondPhaseWord;
        this.tracker = tracker;
        tracker.task(this::takeOver);
    }

    /** Runs on the thread of the tracker, right after BetterModel has started its own clips. */
    private synchronized void takeOver() {
        BUILT_IN.forEach(tracker::stopAnimation);
        if (loop != null) {
            startLoop();
        }
        if (action != null) {
            startAction();
        }
    }

    public synchronized void secondPhase(boolean on) {
        secondPhase = on;
    }

    /** Shows or hides parts of the model, each with everything below it. Names that the model does not have are skipped. */
    public void parts(Collection<String> names, boolean visible) {
        Set<RenderedBone> wanted = names.stream().map(tracker::bone).filter(bone -> bone != null).flatMap(RenderedBone::flatten)
                .collect(Collectors.toSet());
        if (!wanted.isEmpty()) {
            tracker.update(TrackerUpdateAction.togglePart(visible), wanted::contains);
        }
    }

    /** Where a bone is now, counted from the place of the model. */
    public Optional<Vector3f> place(String bone) {
        return Optional.ofNullable(tracker.bone(bone)).map(RenderedBone::worldPosition);
    }

    public boolean has(String clip) {
        return tracker.renderer().animation(clip).isPresent();
    }

    /** Length of a clip in ticks, or 0 when the model does not have it. */
    public synchronized int ticks(String clip) {
        return tracker.renderer().animation(variant(clip)).map(found -> Math.round(found.length() * 20)).orElse(0);
    }

    /** Asks for a loop. Call it often: it changes nothing while the same loop plays, and waits for a running action. */
    public synchronized void loop(String clip, DoubleSupplier speed) {
        if (action != null && finished == actionNumber) {
            action = null;
        }
        String next = variant(clip);
        if (action != null && loop != null || next.equals(loop) || !has(next)) {
            return;
        }
        String before = loop;
        loop = next;
        loopSpeed = speed;
        startLoop();
        if (before != null) {
            tracker.stopAnimation(before);
        }
    }

    /** Plays a clip once over the loop. With {@code hold} the last pose stays, as for a death. */
    public synchronized void play(String clip, boolean hold) {
        String before = action;
        action = variant(clip);
        actionHolds = hold;
        startAction();
        if (before != null && !before.equals(action)) {
            tracker.stopAnimation(before);
        }
    }

    private void startLoop() {
        DoubleSupplier speed = loopSpeed;
        tracker.animate(loop, AnimationModifier.builder().start(BLEND).end(BLEND).type(AnimationIterator.Type.LOOP)
                .speed(() -> (float) speed.getAsDouble()).build());
    }

    private void startAction() {
        int number = ++actionNumber;
        tracker.animate(action, AnimationModifier.builder().start(2).end(actionHolds ? 0 : BLEND)
                .type(actionHolds ? AnimationIterator.Type.HOLD_ON_LAST : AnimationIterator.Type.PLAY_ONCE).build(),
                () -> finished = number);
    }

    private String variant(String clip) {
        return secondPhase ? ClipNames.secondPhase(clip, secondPhaseWord, this::has) : clip;
    }
}
