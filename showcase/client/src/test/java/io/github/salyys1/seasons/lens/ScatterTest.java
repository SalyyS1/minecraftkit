package io.github.salyys1.seasons.lens;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ScatterTest {

    @Test
    void valuesAreEvenAndRepeatable() {
        double sum = 0;
        for (int i = 0; i < 10_000; i++) {
            double value = Scatter.dice(i, 64, -i * 3);
            assertTrue(value >= 0 && value < 1);
            assertEquals(value, Scatter.dice(i, 64, -i * 3));
            sum += value;
        }
        assertEquals(0.5, sum / 10_000, 0.02);
    }

    @Test
    void patchesAreSmooth() {
        for (int x = -50; x < 50; x++) {
            assertTrue(Math.abs(Scatter.patch(x, 7, 9) - Scatter.patch(x + 1, 7, 9)) < 0.25);
        }
    }
}
