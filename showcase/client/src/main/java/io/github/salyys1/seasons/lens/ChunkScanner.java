package io.github.salyys1.seasons.lens;

import java.util.ArrayList;
import java.util.List;
import org.bukkit.ChunkSnapshot;
import org.bukkit.Material;

/** Reads a chunk snapshot and lists what a season changes in it. Safe off the main thread: snapshots are copies. */
final class ChunkScanner {

    private final RoleTable roles;

    ChunkScanner(RoleTable roles) {
        this.roles = roles;
    }

    List<Change> scan(ChunkSnapshot chunk, Season season, int minY, int maxY) {
        List<Change> changes = new ArrayList<>();
        int top = topOfBlocks(chunk, minY, maxY);
        for (int x = 0; x < 16; x++) {
            for (int z = 0; z < 16; z++) {
                scanColumn(chunk, season, x, z, minY, top, changes);
            }
        }
        return changes;
    }

    private void scanColumn(ChunkSnapshot chunk, Season season, int x, int z, int minY, int top, List<Change> changes) {
        int worldX = chunk.getX() * 16 + x;
        int worldZ = chunk.getZ() * 16 + z;
        boolean openSky = true;
        Role above = Role.AIR;
        Material here = chunk.getBlockType(x, top, z);
        for (int y = top; y > minY; y--) {
            Material below = chunk.getBlockType(x, y - 1, z);
            Material belowThat = y - 1 > minY ? chunk.getBlockType(x, y - 2, z) : Material.AIR;
            Role role = roles.role(here, below);
            boolean hidden = role == Role.GROUND && (above == Role.CUBE || above == Role.GROUND);
            if (!hidden) {
                String fake = SeasonPainter.paint(season, role, roles.role(below, belowThat), openSky, worldX, y, worldZ);
                if (fake != null) {
                    changes.add(new Change(worldX, y, worldZ, fake));
                }
            }
            openSky &= role == Role.AIR || role == Role.PLANT || role == Role.PLANT_TOP;
            above = role;
            here = below;
        }
    }

    /** One block above the highest section that contains anything, so covers on top are not missed. */
    private static int topOfBlocks(ChunkSnapshot chunk, int minY, int maxY) {
        for (int section = (maxY - minY) / 16 - 1; section >= 0; section--) {
            if (!chunk.isSectionEmpty(section)) {
                return Math.min(minY + section * 16 + 16, maxY - 1);
            }
        }
        return minY;
    }
}
