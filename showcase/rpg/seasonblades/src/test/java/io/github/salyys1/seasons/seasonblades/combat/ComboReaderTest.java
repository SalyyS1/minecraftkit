package io.github.salyys1.seasons.seasonblades.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class ComboReaderTest {
    private static final Set<String> COMBOS = Set.of("RLR", "RRL", "RLL");

    private final AtomicLong now = new AtomicLong(10_000);
    private final ComboReader reader = new ComboReader(1_200, now::get);

    /** Clicks with 200 ms between them and returns the last answer. */
    private String type(String clicks) {
        String result = "";
        for (char button : clicks.toCharArray()) {
            now.addAndGet(200);
            result = reader.click(button, false, COMBOS);
        }
        return result;
    }

    @Test
    void recognisesEachCombo() {
        COMBOS.forEach(combo -> assertEquals(combo, type(combo)));
    }

    @Test
    void leftClicksAloneNeverStartACombo() {
        type("LLLL");
        assertEquals("", reader.getTyped());
    }

    @Test
    void forgetsAComboThatTakesTooLong() {
        type("RL");
        now.addAndGet(1_300);
        assertEquals("", reader.getTyped());
        assertEquals("", type("R"));
        assertEquals("R", reader.getTyped());
    }

    @Test
    void holdingTheRightButtonNeverCasts() {
        assertEquals("", type("RRRRRRRRRR"));
    }

    @Test
    void aWrongClickMayStartTheNextAttempt() {
        type("RRR");
        assertEquals("R", reader.getTyped());
        assertEquals("RLR", type("LR"));
    }

    @Test
    void onePressOnABlockArrivesTwiceAndCountsOnce() {
        reader.click('R', true, COMBOS);
        reader.click('R', false, COMBOS);
        assertEquals("R", reader.getTyped());
    }

    @Test
    void realClicksThatLagBundlesTogetherAllCount() {
        reader.click('R', false, COMBOS);
        reader.click('R', false, COMBOS);
        assertEquals("RRL", reader.click('L', false, COMBOS));
        reader.click('R', true, COMBOS);
        reader.click('R', false, COMBOS);
        reader.click('R', true, COMBOS);
        reader.click('R', false, COMBOS);
        assertEquals("RR", reader.getTyped(), "two presses on the ground, each with its echo");
    }

    @Test
    void startsCleanAfterACast() {
        type("RLR");
        assertEquals("", reader.getTyped());
    }
}
