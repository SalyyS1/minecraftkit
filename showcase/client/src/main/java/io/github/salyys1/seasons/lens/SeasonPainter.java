package io.github.salyys1.seasons.lens;

/**
 * Decides which block a player should see. Pure logic: roles in, block data string out.
 *
 * <p>One rule keeps this safe: a fake block must have the same collision as the real one. The server
 * checks movement against the real world, so a fake wall or a fake floor makes players rubber-band.
 * That is why snow is always {@code layers=1} (no collision) and why ponds do not freeze.
 */
final class SeasonPainter {

    private SeasonPainter() {
    }

    /**
     * @param here    role of the real block at this position
     * @param below   role of the real block under it
     * @param openSky true if nothing solid is above
     * @return block data to show, or null to keep the real block
     */
    static String paint(Season season, Role here, Role below, boolean openSky, int x, int y, int z) {
        return switch (here) {
            case LEAVES -> leaves(season, x, y, z);
            case GROUND -> ground(season, openSky, x, y, z);
            case PLANT -> plant(season, x, y, z);
            case PLANT_TOP -> season == Season.SPRING ? null : "air";
            case AIR -> cover(season, below, openSky, x, y, z);
            case CUBE, OTHER -> null;
        };
    }

    private static String leaves(Season season, int x, int y, int z) {
        double dice = Scatter.dice(x, y, z);
        double patch = Scatter.patch(x + y * 0.7, z - y * 0.7, 7);
        return switch (season) {
            case SPRING -> dice < 0.06 ? "flowering_azalea_leaves[persistent=true]" : "cherry_leaves[persistent=true]";
            case SUMMER -> patch + (dice - 0.5) * 0.35 < 0.45 ? "azalea_leaves[persistent=true]" : "oak_leaves[persistent=true]";
            case AUTUMN -> autumnLeaves(patch * 0.6 + dice * 0.4);
            case WINTER -> "pale_oak_leaves[persistent=true]";
        };
    }

    /** From dark red to yellow. There are no autumn leaves in vanilla, so these are wool and terracotta. */
    private static String autumnLeaves(double brightness) {
        return brightness < 0.24 ? "red_terracotta"
                : brightness < 0.42 ? "orange_terracotta"
                : brightness < 0.72 ? "orange_wool"
                : "yellow_wool";
    }

    private static String ground(Season season, boolean openSky, int x, int y, int z) {
        double patch = Scatter.patch(x, z, 9) + (Scatter.dice(x, y, z) - 0.5) * 0.3;
        return switch (season) {
            case SPRING -> null;
            case SUMMER -> patch < 0.4 ? "moss_block" : "grass_block";
            case AUTUMN -> patch < 0.6 ? "podzol" : patch < 0.75 ? "coarse_dirt" : null;
            case WINTER -> openSky ? "snow_block" : null;
        };
    }

    private static String plant(Season season, int x, int y, int z) {
        double dice = Scatter.dice(x, y, z);
        return switch (season) {
            case SPRING -> null;
            case SUMMER -> dice < 0.08 ? "dandelion" : dice < 0.16 ? "poppy" : dice < 0.22 ? "cornflower" : "short_grass";
            case AUTUMN -> dice < 0.55 ? litter(x, z) : dice < 0.7 ? "short_dry_grass" : "air";
            case WINTER -> "snow[layers=1]";
        };
    }

    /** What lies on top of a block that has air above it. */
    private static String cover(Season season, Role below, boolean openSky, int x, int y, int z) {
        boolean cubeBelow = below == Role.GROUND || below == Role.CUBE || below == Role.LEAVES;
        if (season == Season.WINTER) {
            return cubeBelow && openSky ? "snow[layers=1]" : null;
        }
        if (season == Season.AUTUMN && below == Role.GROUND && Scatter.dice(x, y, z) < 0.35) {
            return litter(x, z);
        }
        return null;
    }

    private static String litter(int x, int z) {
        return "leaf_litter[segment_amount=" + (1 + (int) (Scatter.dice(x, 1, z) * 4)) + "]";
    }
}
