package io.github.salyys1.seasons.packetscope;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class PhaseTrackerTest {

    @Test
    void serverSideSwitchesWithStartConfiguration() {
        PhaseTracker out = new PhaseTracker(Direction.OUT);
        out.passed("level_chunk_with_light");
        assertEquals(Phase.PLAY, out.phase());
        out.passed("start_configuration");
        assertEquals(Phase.CONFIGURATION, out.phase());
        out.passed("finish_configuration");
        assertEquals(Phase.PLAY, out.phase());
    }

    @Test
    void clientSideSwitchesOnlyWithItsAnswer() {
        PhaseTracker in = new PhaseTracker(Direction.IN);
        in.passed("start_configuration");
        assertEquals(Phase.PLAY, in.phase());
        in.passed("configuration_acknowledged");
        assertEquals(Phase.CONFIGURATION, in.phase());
    }
}
