package io.github.salyys1.seasons.seasonblades.progress;

/** Experience needed for each level: {@code base x level ^ exponent}, rounded. */
public record LevelCurve(int maxLevel, double base, double exponent) {
    /** A level and the experience collected inside it. */
    public record Progress(int level, int experience) {
    }

    public int toNext(int level) {
        return (int) Math.round(base * Math.pow(level, exponent));
    }

    /** Adds experience and carries the rest over as many levels as it pays for. At the cap the bar stays empty. */
    public Progress add(Progress current, int gained) {
        int level = Math.min(current.level(), maxLevel);
        long experience = (long) current.experience() + gained;
        while (level < maxLevel && experience >= toNext(level)) {
            experience -= toNext(level);
            level++;
        }
        return new Progress(level, level == maxLevel ? 0 : (int) experience);
    }
}
