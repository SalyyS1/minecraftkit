package io.github.salyys1.seasons.seasonblades.progress;

import io.github.salyys1.seasons.common.Season;
import java.util.HashMap;
import java.util.Map;

/**
 * Everything about a player that is saved. Immutable, so the database thread can write it while the game goes on.
 *
 * @param season the chosen class, or null before the first choice
 */
public record Profile(Season season, LevelCurve.Progress progress, Map<String, Integer> ranks) {
    public static final Profile NEW = new Profile(null, new LevelCurve.Progress(1, 0), Map.of());

    public Profile {
        ranks = Map.copyOf(ranks);
    }

    public int level() {
        return progress.level();
    }

    public Profile withSeason(Season newSeason) {
        return new Profile(newSeason, progress, ranks);
    }

    public Profile withProgress(LevelCurve.Progress newProgress) {
        return new Profile(season, newProgress, ranks);
    }

    public Profile withRank(String node) {
        Map<String, Integer> raised = new HashMap<>(ranks);
        raised.merge(node, 1, Integer::sum);
        return new Profile(season, progress, raised);
    }
}
