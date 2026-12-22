package io.github.salyys1.seasons.core.logic;

import java.time.Duration;

/**
 * Turns a moment in time into a season. Immutable, so any thread may read it: that is what makes the
 * same class usable on Folia, where no single main thread exists.
 *
 * @param yearStart    epoch milliseconds at which a spring began
 * @param seasonLength length of one season in milliseconds
 */
public record SeasonClock(long yearStart, long seasonLength) {

    public SeasonClock {
        if (seasonLength < 1000) {
            throw new IllegalArgumentException("a season must last at least one second");
        }
    }

    public Moment at(long now) {
        long sinceStart = now - yearStart;
        Season season = Season.values()[(int) Math.floorMod(Math.floorDiv(sinceStart, seasonLength), 4L)];
        long elapsed = Math.floorMod(sinceStart, seasonLength);
        return new Moment(season, (float) elapsed / seasonLength, Duration.ofMillis(seasonLength - elapsed));
    }

    /** A clock on which {@code season} begins right now. */
    public SeasonClock startingWith(Season season, long now) {
        return new SeasonClock(now - season.ordinal() * seasonLength, seasonLength);
    }

    /**
     * @param progress how much of the season has passed, from 0 to 1
     * @param left     time until the next season
     */
    public record Moment(Season season, float progress, Duration left) {

        /** One line for the boss bar and the command, for example {@code Autumn, 4:05 until Winter}. */
        public String describe() {
            long seconds = Math.ceilDiv(left.toMillis(), 1000);
            String time = seconds >= 3600
                    ? "%d:%02d:%02d".formatted(seconds / 3600, seconds / 60 % 60, seconds % 60)
                    : "%d:%02d".formatted(seconds / 60, seconds % 60);
            return season.title() + ", " + time + " until " + season.next().title();
        }
    }
}
