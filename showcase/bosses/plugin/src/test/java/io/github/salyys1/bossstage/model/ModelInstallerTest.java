package io.github.salyys1.bossstage.model;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ModelInstallerTest {
    private static final String MODEL = """
            {"elements": [{"uuid": "box"}, {"uuid": "skin"}, {"uuid": "part"}],
             "outliner": [{"name": "hitbox", "children": ["box"]},
                          {"name": "body", "children": ["skin", {"name": "h_head", "children": [{"name": "b_head", "children": ["part"]}]}]}]}
            """;

    @Test
    void theHeadTakesItsPartsAlongAndTheGolemStaysTheOnlyHitbox() {
        String made = ModelInstaller.prepare(MODEL);
        assertTrue(made.contains("\"hi_head\"") && made.contains("skin"), made);
        assertFalse(made.contains("hitbox") || made.contains("b_head") || made.contains("box") || made.contains("part"), made);
    }

    @Test
    void readsTheNamesOfBlockbenchFive() {
        String made = ModelInstaller.prepare("""
                {"groups": [{"uuid": "a", "name": "hitbox"}, {"uuid": "b", "name": "body"}], "elements": [{"uuid": "box"}, {"uuid": "skin"}],
                 "outliner": [{"uuid": "a", "children": ["box"]}, {"uuid": "b", "children": ["skin"]}]}""");
        assertTrue(made.contains("skin") && !made.contains("\"box\""), made);
    }

    @Test
    void modelsWithoutBoxesAreLeftAsTheyAre() {
        String plain = "{\"elements\": [], \"outliner\": [{\"name\": \"hi_head\", \"children\": []}]}";
        assertEquals(plain, ModelInstaller.prepare(plain));
    }
}
