package io.github.salyys1.bossstage;

import io.github.salyys1.bossstage.fight.BossFight;
import io.github.salyys1.bossstage.npc.NpcActor;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import java.util.logging.Level;
import java.util.logging.Logger;

/** Everything that is on stage right now. */
final class Stage {
    private final Logger logger;
    private final List<BossFight> bosses = new ArrayList<>();
    private final List<NpcActor> characters = new ArrayList<>();

    Stage(Logger logger) {
        this.logger = logger;
    }

    void add(BossFight fight) {
        bosses.add(fight);
    }

    void add(NpcActor actor) {
        characters.add(actor);
    }

    List<BossFight> bosses() {
        return List.copyOf(bosses);
    }

    List<NpcActor> characters() {
        return List.copyOf(characters);
    }

    Optional<BossFight> byEntity(UUID id) {
        return bosses.stream().filter(fight -> fight.id().equals(id)).findFirst();
    }

    void tick() {
        characters.forEach(NpcActor::tick);
        for (BossFight fight : bosses()) {
            boolean alive;
            try {
                alive = fight.tick();
            } catch (RuntimeException broken) {
                // One broken boss must not leave quads and bars behind or stop the others.
                logger.log(Level.SEVERE, "Boss " + fight.spec().id() + " was stopped after an error", broken);
                fight.remove();
                alive = false;
            }
            if (!alive) {
                bosses.remove(fight);
            }
        }
    }

    int clear() {
        int count = bosses.size() + characters.size();
        bosses.forEach(BossFight::remove);
        characters.forEach(NpcActor::remove);
        bosses.clear();
        characters.clear();
        return count;
    }
}
