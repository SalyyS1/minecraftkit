package io.github.salyys1.seasons.petalrush;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/** The rules of the game: phases, time and points. No Minestom class, so the tests need no server. Time is counted in ticks. */
final class Round {
    static final int TICKS = 20;
    /** Blossoms lost to a hit or to a fall. */
    static final int LOSS = 3;
    /** Nobody can be shaken again for this long. */
    static final int SHAKE_PROTECTION = 3 * TICKS;

    enum Phase {LOBBY, COUNTDOWN, PLAYING, RESULT}

    enum Change {NONE, SECOND, PHASE}

    enum Medal {NONE, BRONZE, SILVER, GOLD}

    /** Length of each phase in seconds. The lobby time starts to run when the first player is ready. */
    record Times(int lobby, int countdown, int playing, int result) {
        int of(Phase phase) {
            return TICKS * switch (phase) {
                case LOBBY -> lobby;
                case COUNTDOWN -> countdown;
                case PLAYING -> playing;
                case RESULT -> result;
            };
        }
    }

    /** Players with the same score share a place. */
    record Standing(UUID player, int score, int place) {
    }

    private final Times times;
    private final Set<UUID> present = new LinkedHashSet<>();
    private final Set<UUID> ready = new LinkedHashSet<>();
    private final Map<UUID, Integer> scores = new LinkedHashMap<>();
    private final Map<UUID, Integer> protectedFor = new HashMap<>();
    private Phase phase = Phase.LOBBY;
    private int left;

    Round(Times times) {
        this.times = times;
        this.left = times.of(Phase.LOBBY);
    }

    Phase phase() {
        return phase;
    }

    int secondsLeft() {
        return (left + TICKS - 1) / TICKS;
    }

    /** 1 at the start of a phase, 0 at its end. */
    float shareLeft() {
        return Math.clamp((float) left / times.of(phase), 0f, 1f);
    }

    /** Whether the lobby waits for somebody to say that they are ready. */
    boolean waiting() {
        return phase == Phase.LOBBY && ready.isEmpty();
    }

    int readyCount() {
        return ready.size();
    }

    int presentCount() {
        return present.size();
    }

    boolean racing(UUID player) {
        return phase == Phase.PLAYING && scores.containsKey(player);
    }

    void join(UUID player) {
        present.add(player);
    }

    void leave(UUID player) {
        present.remove(player);
        ready.remove(player);
        if (phase != Phase.RESULT) scores.remove(player);
    }

    /** Returns false when it changes nothing: already ready, unknown, or a round is running. */
    boolean ready(UUID player) {
        return phase == Phase.LOBBY && present.contains(player) && ready.add(player);
    }

    Change tick() {
        if (phase != Phase.LOBBY && present.isEmpty()) return enter(Phase.LOBBY);
        protectedFor.replaceAll((player, ticks) -> ticks - 1);
        protectedFor.values().removeIf(ticks -> ticks <= 0);
        switch (phase) {
            case LOBBY -> {
                if (ready.isEmpty()) {
                    left = times.of(Phase.LOBBY);
                    return Change.NONE;
                }
                if (ready.size() == present.size()) return enter(Phase.COUNTDOWN);
            }
            case PLAYING -> {
                if (scores.isEmpty()) return enter(Phase.LOBBY);
            }
            default -> {
            }
        }
        if (--left <= 0) {
            return enter(switch (phase) {
                case LOBBY -> Phase.COUNTDOWN;
                case COUNTDOWN -> Phase.PLAYING;
                case PLAYING -> Phase.RESULT;
                case RESULT -> Phase.LOBBY;
            });
        }
        return left % TICKS == 0 ? Change.SECOND : Change.NONE;
    }

    private Change enter(Phase next) {
        phase = next;
        left = times.of(next);
        if (next == Phase.PLAYING) {
            scores.clear();
            protectedFor.clear();
            present.forEach(player -> scores.put(player, 0));
        } else if (next == Phase.LOBBY) {
            ready.clear();
            scores.clear();
        }
        return Change.PHASE;
    }

    /** Returns the new score, or -1 when this player is not in the race. */
    int collect(UUID player, int worth) {
        return racing(player) ? scores.merge(player, worth, Integer::sum) : -1;
    }

    /** A hit. Returns how many blossoms fall to the ground. */
    int shake(UUID victim) {
        if (!racing(victim) || protectedFor.containsKey(victim)) return 0;
        protectedFor.put(victim, SHAKE_PROTECTION);
        return lose(victim);
    }

    /** A fall from the island. Returns how many blossoms are gone. */
    int fall(UUID player) {
        return racing(player) ? lose(player) : 0;
    }

    private int lose(UUID player) {
        int score = scores.get(player), lost = Math.min(LOSS, score);
        scores.put(player, score - lost);
        return lost;
    }

    int score(UUID player) {
        return scores.getOrDefault(player, 0);
    }

    /** Best first. After the end it keeps players who left during the ceremony. */
    List<Standing> standings() {
        List<Map.Entry<UUID, Integer>> sorted = new ArrayList<>(scores.entrySet());
        sorted.sort(Map.Entry.comparingByValue(Comparator.reverseOrder()));
        List<Standing> result = new ArrayList<>();
        for (int i = 0; i < sorted.size(); i++) {
            int score = sorted.get(i).getValue();
            int place = i > 0 && result.get(i - 1).score() == score ? result.get(i - 1).place() : i + 1;
            result.add(new Standing(sorted.get(i).getKey(), score, place));
        }
        return result;
    }

    /** A goal for somebody who plays alone. It grows with the length of the round. */
    Medal medal(int score) {
        double perMinute = score * 60.0 / times.playing();
        return perMinute >= 32 ? Medal.GOLD : perMinute >= 22 ? Medal.SILVER : perMinute >= 12 ? Medal.BRONZE : Medal.NONE;
    }
}
