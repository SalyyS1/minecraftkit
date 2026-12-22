package io.github.salyys1.seasons.lens;

import java.util.EnumMap;
import java.util.Map;
import java.util.Set;
import org.bukkit.Material;
import org.bukkit.Tag;

/** Sorts every block type into a {@link Role} once at startup. Read-only afterwards, so scans may use it off the main thread. */
final class RoleTable {

    private static final Set<Material> GROUND = Set.of(
            Material.GRASS_BLOCK, Material.MOSS_BLOCK, Material.PODZOL, Material.MYCELIUM, Material.COARSE_DIRT);
    private static final Set<Material> PLANTS = Set.of(
            Material.SHORT_GRASS, Material.FERN, Material.BUSH, Material.DEAD_BUSH, Material.SHORT_DRY_GRASS,
            Material.TALL_DRY_GRASS, Material.PINK_PETALS, Material.WILDFLOWERS, Material.LEAF_LITTER);
    private static final Set<Material> TWO_BLOCK_PLANTS = Set.of(
            Material.TALL_GRASS, Material.LARGE_FERN, Material.PEONY, Material.LILAC, Material.ROSE_BUSH, Material.SUNFLOWER);

    private final Map<Material, Role> roles = new EnumMap<>(Material.class);

    RoleTable() {
        for (Material material : Material.values()) {
            if (!material.isLegacy() && material.isBlock()) {
                roles.put(material, classify(material));
            }
        }
    }

    private static Role classify(Material material) {
        if (material.isAir()) {
            return Role.AIR;
        }
        if (Tag.LEAVES.isTagged(material)) {
            return Role.LEAVES;
        }
        if (GROUND.contains(material)) {
            return Role.GROUND;
        }
        if (PLANTS.contains(material) || TWO_BLOCK_PLANTS.contains(material) || Tag.SMALL_FLOWERS.isTagged(material)) {
            return Role.PLANT;
        }
        return material.isOccluding() ? Role.CUBE : Role.OTHER;
    }

    /** Role of a block; the block below is needed to tell the upper half of a two-block plant. */
    Role role(Material here, Material below) {
        return here == below && TWO_BLOCK_PLANTS.contains(here) ? Role.PLANT_TOP : roles.get(here);
    }
}
