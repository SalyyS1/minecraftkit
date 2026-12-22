package io.github.salyys1.seasons.lens;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

/**
 * Circle that grows from one point and releases every change it has passed, nearest first.
 * The budget limits a tick; what does not fit stays queued and leaves with the next tick.
 */
final class Wipe {

    private record Entry(double distance, Change change) {
    }

    private final PriorityQueue<Entry> queue = new PriorityQueue<>(Comparator.comparingDouble(Entry::distance));
    private final double originX;
    private final double originZ;
    private final double speed;
    private double radius;

    Wipe(double originX, double originZ, double blocksPerTick) {
        this.originX = originX;
        this.originZ = originZ;
        this.speed = blocksPerTick;
    }

    void add(List<Change> changes) {
        changes.forEach(change -> queue.add(new Entry(change.distanceTo(originX, originZ), change)));
    }

    /** Forgets queued changes of a chunk that the client no longer has. */
    void dropChunk(int chunkX, int chunkZ) {
        queue.removeIf(entry -> entry.change.x() >> 4 == chunkX && entry.change.z() >> 4 == chunkZ);
    }

    /**
     * Grows the circle by one tick, but never past {@code limit}, and returns the changes to send now.
     *
     * @param limit distance up to which the world has been scanned
     */
    List<Change> advance(double limit, int budget) {
        radius = Math.max(radius, Math.min(radius + speed, limit));
        List<Change> due = new ArrayList<>();
        while (due.size() < budget && !queue.isEmpty() && queue.peek().distance <= radius) {
            due.add(queue.poll().change);
        }
        return due;
    }

    /** Distance from the centre of the wipe to the nearest edge of a chunk. */
    double distanceToChunk(int chunkX, int chunkZ) {
        double dx = Math.max(0, Math.max(chunkX * 16 - originX, originX - (chunkX * 16 + 16)));
        double dz = Math.max(0, Math.max(chunkZ * 16 - originZ, originZ - (chunkZ * 16 + 16)));
        return Math.hypot(dx, dz);
    }

    boolean isEmpty() {
        return queue.isEmpty();
    }
}
