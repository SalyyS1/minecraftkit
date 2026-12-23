package io.github.salyys1.seasons.seasonquests.arena;

/**
 * The schedule of one arena event as a state machine. {@link #tick} is called once per second with two numbers from the
 * world and answers with the phase that has just begun. It never touches the game, so every path is unit tested.
 */
public final class EventRun {
    public enum Phase { COUNTDOWN, WAVE, BREAK, BOSS, WON, LOST }

    /**
     * @param emptySeconds the event is lost when no living player was in the arena for this long
     * @param fightSeconds longest time for one wave or for the boss
     */
    public record Settings(int countdownSeconds, int waves, int breakSeconds, int emptySeconds, int fightSeconds) {
    }

    private final Settings settings;
    private Phase phase = Phase.COUNTDOWN;
    private int wave;
    private int secondsLeft;
    private int secondsEmpty;

    public EventRun(Settings settings) {
        this.settings = settings;
        this.secondsLeft = settings.countdownSeconds();
    }

    /** Returns the phase that starts now, or null while nothing changes. */
    public Phase tick(int livingPlayers, int livingEnemies) {
        if (isOver()) {
            return null;
        }
        secondsEmpty = livingPlayers > 0 ? 0 : secondsEmpty + 1;
        if (secondsEmpty >= settings.emptySeconds()) {
            return enter(Phase.LOST, 0);
        }
        secondsLeft--;
        return switch (phase) {
            case COUNTDOWN, BREAK -> secondsLeft > 0 ? null : nextFight();
            case WAVE -> {
                if (livingEnemies == 0) {
                    yield enter(Phase.BREAK, settings.breakSeconds());
                }
                yield secondsLeft > 0 ? null : enter(Phase.LOST, 0);
            }
            case BOSS -> {
                if (livingEnemies == 0) {
                    yield enter(Phase.WON, 0);
                }
                yield secondsLeft > 0 ? null : enter(Phase.LOST, 0);
            }
            case WON, LOST -> null;
        };
    }

    private Phase nextFight() {
        if (wave == settings.waves()) {
            return enter(Phase.BOSS, settings.fightSeconds());
        }
        wave++;
        return enter(Phase.WAVE, settings.fightSeconds());
    }

    private Phase enter(Phase next, int seconds) {
        phase = next;
        secondsLeft = seconds;
        return next;
    }

    public Phase getPhase() {
        return phase;
    }

    /** 1 for the first wave. */
    public int getWave() {
        return wave;
    }

    public int getSecondsLeft() {
        return secondsLeft;
    }

    public boolean isOver() {
        return phase == Phase.WON || phase == Phase.LOST;
    }
}
