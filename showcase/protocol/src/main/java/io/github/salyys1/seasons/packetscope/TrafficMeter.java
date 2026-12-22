package io.github.salyys1.seasons.packetscope;

import java.util.ArrayDeque;
import java.util.Comparator;
import java.util.Deque;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.atomic.LongAdder;

/**
 * Counts packets of one connection. {@link #count} runs on the network thread for every packet and only adds
 * numbers; {@link #closeSecond} and the reading methods run on the main thread.
 */
final class TrafficMeter {

    /** Rates are averages over this many seconds, so the list does not jump around. */
    static final int WINDOW = 5;
    /** Seconds of history for the small graph. */
    static final int HISTORY = 24;

    record Kind(Direction direction, String name) {
    }

    record Rate(Kind kind, double packetsPerSecond, double bytesPerSecond) {
    }

    private record Sum(long packets, long bytes) {

        private static final Sum ZERO = new Sum(0, 0);

        Sum plus(Sum other) {
            return new Sum(packets + other.packets, bytes + other.bytes);
        }
    }

    private static final class Cell {
        private final LongAdder packets = new LongAdder();
        private final LongAdder bytes = new LongAdder();
    }

    private final AtomicReference<ConcurrentHashMap<Kind, Cell>> current = new AtomicReference<>(new ConcurrentHashMap<>());
    private final Deque<Map<Kind, Sum>> seconds = new ArrayDeque<>();
    private final Deque<Long> history = new ArrayDeque<>();

    void count(Kind kind, int bytes) {
        Cell cell = current.get().computeIfAbsent(kind, key -> new Cell());
        cell.packets.increment();
        cell.bytes.add(bytes);
    }

    /** Call once per second. */
    void closeSecond() {
        // A packet that is being counted during the swap may be lost. A meter can live with that; a lock per packet could not.
        Map<Kind, Sum> second = new HashMap<>();
        current.getAndSet(new ConcurrentHashMap<>())
                .forEach((kind, cell) -> second.put(kind, new Sum(cell.packets.sum(), cell.bytes.sum())));
        seconds.addLast(second);
        if (seconds.size() > WINDOW) {
            seconds.removeFirst();
        }
        history.addLast(second.values().stream().mapToLong(Sum::packets).sum());
        if (history.size() > HISTORY) {
            history.removeFirst();
        }
    }

    /** The busiest kinds that pass the filter, most packets first. */
    List<Rate> top(PacketFilter filter, int limit) {
        Map<Kind, Sum> sums = new HashMap<>();
        for (Map<Kind, Sum> second : seconds) {
            second.forEach((kind, sum) -> {
                if (filter.accepts(kind)) {
                    sums.merge(kind, sum, Sum::plus);
                }
            });
        }
        return sums.entrySet().stream().map(entry -> rate(entry.getKey(), entry.getValue()))
                .sorted(Comparator.comparingDouble(Rate::packetsPerSecond).reversed().thenComparing(rate -> rate.kind.name))
                .limit(limit).toList();
    }

    /** Everything in one direction, added up. */
    Rate total(Direction direction) {
        Sum sum = seconds.stream().flatMap(second -> second.entrySet().stream())
                .filter(entry -> entry.getKey().direction == direction)
                .map(Map.Entry::getValue).reduce(Sum.ZERO, Sum::plus);
        return rate(new Kind(direction, "total"), sum);
    }

    /** Packets per second, both directions, oldest first. */
    List<Long> history() {
        return List.copyOf(history);
    }

    private Rate rate(Kind kind, Sum sum) {
        double span = Math.max(1, seconds.size());
        return new Rate(kind, sum.packets / span, sum.bytes / span);
    }
}
