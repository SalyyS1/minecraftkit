package io.github.salyys1.seasons.seasonblades.progress;

import io.github.salyys1.seasons.common.Season;
import java.util.HashMap;
import java.util.Map;

/**
 * Everything about a player that is saved. Immutable, so the database thread can write it while the game goes on.
 *
 * @param season the chosen class, or null before the first choice
 */
public record PlayerProfile(Season season, LevelCurve.Progress progress, Map<String, Integer> ranks) {
    public static final PlayerProfile NEW = new PlayerProfile(null, new LevelCurve.Progress(1, 0), Map.of());

    public PlayerProfile {
        ranks = Map.copyOf(ranks);
    }

    public int level() {
        return progress.level();
    }

    public PlayerProfile withSeason(Season newSeason) {
        return new PlayerProfile(newSeason, progress, ranks);
    }

    public PlayerProfile withProgress(LevelCurve.Progress newProgress) {
        return new PlayerProfile(season, newProgress, ranks);
    }

    public PlayerProfile withRank(String node) {
        Map<String, Integer> raised = new HashMap<>(ranks);
        raised.merge(node, 1, Integer::sum);
        return new PlayerProfile(season, progress, raised);
    }
}
