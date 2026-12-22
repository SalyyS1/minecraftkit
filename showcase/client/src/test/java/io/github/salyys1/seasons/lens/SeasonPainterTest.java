package io.github.salyys1.seasons.lens;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Set;
import java.util.TreeSet;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;

class SeasonPainterTest {

    private static final Set<String> FULL_CUBES = Set.of(
            "flowering_azalea_leaves", "cherry_leaves", "azalea_leaves", "oak_leaves", "pale_oak_leaves",
            "red_terracotta", "orange_terracotta", "orange_wool", "yellow_wool",
            "moss_block", "grass_block", "podzol", "coarse_dirt", "snow_block");
    private static final Set<String> NO_COLLISION = Set.of(
            "air", "snow[layers=1]", "short_grass", "short_dry_grass", "dandelion", "poppy", "cornflower",
            "leaf_litter[segment_amount=1]", "leaf_litter[segment_amount=2]",
            "leaf_litter[segment_amount=3]", "leaf_litter[segment_amount=4]");

    @ParameterizedTest
    @EnumSource(Season.class)
    void solidBlocksStaySolid(Season season) {
        for (Role role : Set.of(Role.LEAVES, Role.GROUND)) {
            for (String fake : everythingPaintedFor(season, role)) {
                assertTrue(FULL_CUBES.contains(fake.split("\\[")[0]), fake);
            }
        }
    }

    @ParameterizedTest
    @EnumSource(Season.class)
    void walkThroughBlocksStayWalkThrough(Season season) {
        for (Role role : Set.of(Role.AIR, Role.PLANT, Role.PLANT_TOP)) {
            assertTrue(NO_COLLISION.containsAll(everythingPaintedFor(season, role)), season + " " + role);
        }
    }

    @ParameterizedTest
    @EnumSource(Season.class)
    void buildingsAreNeverReplaced(Season season) {
        assertTrue(everythingPaintedFor(season, Role.CUBE).isEmpty());
        assertTrue(everythingPaintedFor(season, Role.OTHER).isEmpty());
    }

    @Test
    void snowNeedsOpenSkyAndACubeBelow() {
        assertEquals("snow[layers=1]", SeasonPainter.paint(Season.WINTER, Role.AIR, Role.GROUND, true, 0, 64, 0));
        assertNull(SeasonPainter.paint(Season.WINTER, Role.AIR, Role.GROUND, false, 0, 64, 0));
        assertNull(SeasonPainter.paint(Season.WINTER, Role.AIR, Role.OTHER, true, 0, 64, 0));
    }

    private static Set<String> everythingPaintedFor(Season season, Role here) {
        Set<String> seen = new TreeSet<>();
        for (int x = 0; x < 60; x++) {
            for (int z = 0; z < 60; z++) {
                for (Role below : Role.values()) {
                    String fake = SeasonPainter.paint(season, here, below, z % 2 == 0, x, 64, z);
                    if (fake != null) {
                        seen.add(fake);
                    }
                }
            }
        }
        return seen;
    }
}
