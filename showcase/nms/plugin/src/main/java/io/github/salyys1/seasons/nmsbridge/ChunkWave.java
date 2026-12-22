package io.github.salyys1.seasons.nmsbridge;

import io.github.salyys1.seasons.nmsbridge.api.ChunkPoint;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

/** Chunks that still need a colour, nearest first. A small batch per tick spreads the redraw on the client. */
final class ChunkWave {

    private final PriorityQueue<ChunkPoint> waiting;

    ChunkWave(double originX, double originZ, Collection<ChunkPoint> chunks) {
        waiting = new PriorityQueue<>(Comparator.comparingDouble((ChunkPoint chunk) -> chunk.distanceTo(originX, originZ))
                .thenComparingInt(ChunkPoint::x).thenComparingInt(ChunkPoint::z));
        waiting.addAll(chunks);
    }

    void add(ChunkPoint chunk) {
        if (!waiting.contains(chunk)) {
            waiting.add(chunk);
        }
    }

    void drop(ChunkPoint chunk) {
        waiting.remove(chunk);
    }

    List<ChunkPoint> next(int batch) {
        List<ChunkPoint> chunks = new ArrayList<>(batch);
        while (chunks.size() < batch && !waiting.isEmpty()) {
            chunks.add(waiting.poll());
        }
        return chunks;
    }

    boolean isEmpty() {
        return waiting.isEmpty();
    }
}
