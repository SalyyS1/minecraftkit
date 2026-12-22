package io.github.salyys1.seasons.seasonblades.combat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DamageFormulaTest {
    private final DamageFormula formula = new DamageFormula(6, 0.06, 1.6);

    @ParameterizedTest
    @CsvSource({
        // power, level, tree bonus, critical, defense, expected
        "1.0,  1, 0.0, false,   0,  6.0",
        "2.0,  1, 0.0, false,   0, 12.0",
        "1.0, 11, 0.0, false,   0,  9.6",
        "1.0,  1, 0.2, false,   0,  7.2",
        "1.0,  1, 0.0, true,    0,  9.6",
        "1.0,  1, 0.0, false, 100,  3.0",
        "3.0, 30, 0.35, true,  40, 76.094"
    })
    void matchesTheBalanceTable(double power, int level, double bonus, boolean critical, double defense, double expected) {
        assertEquals(expected, formula.damage(power, level, bonus, critical, defense), 0.001);
    }

    @Test
    void defenseNeverStopsAllDamageAndNeverAddsAny() {
        assertTrue(formula.damage(1, 1, 0, false, 1_000_000) > 0);
        assertEquals(6, formula.damage(1, 1, 0, false, -50));
    }

    @Test
    void healingIgnoresLuck() {
        assertEquals(formula.damage(0.5, 10, 0.1, false, 0), formula.healing(0.5, 10, 0.1));
    }
}
