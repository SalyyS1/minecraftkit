package io.github.salyys1.bossstage.data;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import org.junit.jupiter.api.Test;

class ClipNamesTest {
    @Test
    void secondPhaseTakesTheWordOfTheBoss() {
        Set<String> clips = Set.of("walk", "walk_burning", "walk2", "idle", "idle2", "roar");
        assertEquals("walk_burning", ClipNames.secondPhase("walk", "burning", clips::contains));
        assertEquals("idle2", ClipNames.secondPhase("idle", "burning", clips::contains), "a model of version 1.0");
        assertEquals("roar", ClipNames.secondPhase("roar", "burning", clips::contains), "one clip for both phases");
    }

    @Test
    void aJobFallsBackToAClipWithItsName() {
        assertEquals("knead", ClipNames.job("work", "knead", Set.of("knead", "idle")::contains));
        assertEquals("work", ClipNames.job("work", "knead", Set.of("work", "idle")::contains), "a model of version 1.0");
        assertEquals("work", ClipNames.job("work", null, Set.of("idle")::contains));
    }
}
