package io.github.salyys1.bossstage.fight;

import io.github.salyys1.bossstage.data.Charge;
import io.github.salyys1.bossstage.data.HitSpec;
import io.github.salyys1.bossstage.data.SkillSpec;
import io.github.salyys1.bossstage.shape.Facing;
import io.github.salyys1.bossstage.shape.Shape;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.function.Supplier;
import org.bukkit.Location;

/** One skill in progress. Draws each warning in time and reports each hit on the tick it lands. */
final class Cast {
    /** Receives the hits with the place they were announced for. */
    interface Impact {
        void land(HitSpec hit, Location center, Facing facing);
    }

    private static final class Planned {
        final HitSpec hit;
        final int warnAt;
        final int landAt;
        Location center;

        Planned(HitSpec hit, int warnAt, int landAt) {
            this.hit = hit;
            this.warnAt = warnAt;
            this.landAt = landAt;
        }
    }

    private record Sign(Telegraph telegraph, int until) {
    }

    private final Location origin;
    private final Facing facing;
    private final Supplier<Location> target;
    private final Impact impact;
    private final List<Planned> plan = new ArrayList<>();
    private final List<Sign> signs = new ArrayList<>();
    private final int length;
    private final Charge charge;
    private int tick;

    /** @param target where the target stands now, asked when the warning of a TARGET hit appears */
    Cast(SkillSpec skill, Location origin, Facing facing, double warning, Supplier<Location> target, Impact impact) {
        this.origin = origin;
        this.facing = facing;
        this.target = target;
        this.impact = impact;
        length = ticks(skill.length());
        charge = skill.charge();
        for (HitSpec hit : skill.hits()) {
            plan.add(new Planned(hit, Math.max(1, ticks(hit.at() - warning)), ticks(hit.at())));
        }
    }

    static int ticks(double seconds) {
        return (int) Math.round(seconds * 20);
    }

    /** @return false when the clip is over */
    boolean tick() {
        tick++;
        for (int i = 0; i < plan.size(); i++) {
            Planned next = plan.get(i);
            if (tick == next.warnAt && next.hit.shape() != Shape.SELF) {
                warn(i);
            }
            if (tick == next.landAt) {
                impact.land(next.hit, center(next), facing);
            }
        }
        signs.forEach(sign -> sign.telegraph.tick());
        signs.removeIf(sign -> {
            boolean over = tick >= sign.until;
            if (over) {
                sign.telegraph.remove();
            }
            return over;
        });
        return tick < length;
    }

    /** What gathers on the boss, as long as the first hit has not landed. */
    Optional<Charge> gathering() {
        return Optional.ofNullable(charge).filter(found -> tick > 4 && !plan.isEmpty() && tick < plan.getFirst().landAt);
    }

    private Location center(Planned planned) {
        if (planned.center == null) {
            planned.center = planned.hit.shape() == Shape.TARGET ? target.get() : origin;
        }
        return planned.center;
    }

    /** Hits on the same floor share the warning of the first one; it stays until the last has landed. */
    private void warn(int index) {
        Planned first = plan.get(index);
        if (index > 0 && plan.get(index - 1).hit.sameArea(first.hit) && first.warnAt <= plan.get(index - 1).landAt) {
            return;
        }
        int last = index;
        while (last + 1 < plan.size() && plan.get(last + 1).hit.sameArea(first.hit) && plan.get(last + 1).warnAt <= plan.get(last).landAt) {
            last++;
        }
        signs.add(new Sign(new Telegraph(center(first), facing, first.hit, first.landAt - tick), plan.get(last).landAt));
    }

    void cancel() {
        signs.forEach(sign -> sign.telegraph.remove());
        signs.clear();
    }
}
