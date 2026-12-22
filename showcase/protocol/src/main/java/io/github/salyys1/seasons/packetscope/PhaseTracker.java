package io.github.salyys1.seasons.packetscope;

/**
 * Follows one direction of a connection between play and configuration.
 *
 * <p>The two directions switch at different moments: the server stops sending play packets when it sends
 * {@code start_configuration}, but keeps receiving them until the client answers with
 * {@code configuration_acknowledged}. So each direction needs a tracker of its own.
 */
final class PhaseTracker {

    private final String leavesPlay;
    private Phase phase = Phase.PLAY;

    PhaseTracker(Direction direction) {
        this.leavesPlay = direction == Direction.OUT ? "start_configuration" : "configuration_acknowledged";
    }

    /** Phase in which the next packet has to be read. */
    Phase phase() {
        return phase;
    }

    /** Must see every packet in order. The switch applies to the packet after this one. */
    void passed(String name) {
        if (phase == Phase.PLAY && name.equals(leavesPlay)) {
            phase = Phase.CONFIGURATION;
        } else if (phase == Phase.CONFIGURATION && name.equals("finish_configuration")) {
            phase = Phase.PLAY;
        }
    }
}
