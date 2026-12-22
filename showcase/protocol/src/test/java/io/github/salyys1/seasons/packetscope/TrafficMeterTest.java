package io.github.salyys1.seasons.packetscope;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class TrafficMeterTest {

    private static final TrafficMeter.Kind MOVE = new TrafficMeter.Kind(Direction.IN, "move_player_pos");
    private static final TrafficMeter.Kind CHUNK = new TrafficMeter.Kind(Direction.OUT, "level_chunk_with_light");

    private final TrafficMeter meter = new TrafficMeter();

    @Test
    void averagesOverTheSecondsSoFar() {
        count(MOVE, 20, 10);
        meter.closeSecond();
        count(MOVE, 10, 10);
        meter.closeSecond();
        assertEquals(new TrafficMeter.Rate(MOVE, 15, 150), meter.top(PacketFilter.ALL, 5).getFirst());
    }

    @Test
    void forgetsWhatIsOlderThanTheWindow() {
        count(MOVE, 100, 1);
        for (int i = 0; i <= TrafficMeter.WINDOW; i++) {
            meter.closeSecond();
        }
        assertEquals(List.of(), meter.top(PacketFilter.ALL, 5));
    }

    @Test
    void sortsLimitsAndFilters() {
        count(MOVE, 3, 5);
        count(CHUNK, 7, 9000);
        meter.closeSecond();
        assertEquals(List.of(CHUNK), kinds(PacketFilter.ALL, 1));
        assertEquals(List.of(MOVE), kinds(new PacketFilter(Direction.IN, ""), 5));
        assertEquals(List.of(CHUNK), kinds(new PacketFilter(null, "Chunk"), 5));
        assertEquals(63_000, meter.total(Direction.OUT).bytesPerSecond());
    }

    @Test
    void graphScalesToTheHighestSecond() {
        assertEquals("▁▄█", Readable.graph(List.of(0L, 50L, 100L)));
        assertEquals("", Readable.graph(List.of()));
    }

    private List<TrafficMeter.Kind> kinds(PacketFilter filter, int limit) {
        return meter.top(filter, limit).stream().map(TrafficMeter.Rate::kind).toList();
    }

    private void count(TrafficMeter.Kind kind, int packets, int bytes) {
        for (int i = 0; i < packets; i++) {
            meter.count(kind, bytes);
        }
    }
}
