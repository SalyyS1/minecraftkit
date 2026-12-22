package io.github.salyys1.seasons.petalrush;

import net.hollowcube.schem.Schematic;
import net.hollowcube.schem.reader.SchematicReader;
import net.kyori.adventure.key.Key;
import net.minestom.server.coordinate.Point;
import net.minestom.server.coordinate.Pos;
import net.minestom.server.instance.Chunk;
import net.minestom.server.instance.InstanceContainer;
import net.minestom.server.instance.InstanceManager;
import net.minestom.server.instance.LightingChunk;
import net.minestom.server.instance.block.Block;
import net.minestom.server.registry.RegistryKey;
import net.minestom.server.ServerProcess;
import net.minestom.server.world.DimensionType;
import net.minestom.server.world.biome.Biome;

import java.io.IOException;
import java.io.InputStream;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** The spring island: reads the schematic into an instance, lights it once and finds the places for blossoms. */
final class Island {
    /** The schematic is anchored at the place where players arrive. */
    static final Pos ARRIVAL = new Pos(0.5, 53, 38.5, 180, 0);
    private static final int SIZE = 72;
    private static final Set<String> NO_FLOOR = Set.of("_leaves", "_fence", "_wall", "_fence_gate", "_pane", "lantern", "_trapdoor", "_door", "iron_bars", "chain", "bamboo", "_head", "campfire", "cactus");

    private Island() {
    }

    static InstanceContainer load(ServerProcess server) throws IOException {
        // The biome and the dimension are the files of the map's data pack. They go to a client while it joins: register them early.
        RegistryKey<Biome> biome = server.biome().register(Key.key("seasons:spring"), Vanilla.read(server, Biome.REGISTRY_CODEC, "/world/biome.json"));
        RegistryKey<DimensionType> dimension = server.dimensionType().register(Key.key("seasons:spring"), Vanilla.read(server, DimensionType.REGISTRY_CODEC, "/world/dimension_type.json"));

        InstanceManager instances = server.instance();
        InstanceContainer island = instances.createInstanceContainer(dimension);
        island.setChunkSupplier(LightingChunk::new);        // plain chunks have no light: everything would be black
        island.setTimeRate(0);

        int edge = SIZE >> 4;
        for (int x = -edge - 1; x <= edge; x++) {
            for (int z = -edge - 1; z <= edge; z++) {
                Chunk chunk = island.loadChunk(x, z).join();
                chunk.getSections().forEach(section -> section.biomePalette().fill(server.biome().getId(biome)));
            }
        }
        Schematic schematic = read();
        Map<Long, Chunk> chunks = new HashMap<>();
        try {
            schematic.forEachBlock((offset, block) -> {
                if (block.isAir()) return;
                Point at = offset.add(ARRIVAL.blockX(), ARRIVAL.blockY(), ARRIVAL.blockZ());
                long key = ((long) at.chunkX() << 32) | (at.chunkZ() & 0xFFFFFFFFL);
                // Writing to a chunk directly is much faster than Instance.setBlock, but the caller has to hold its lock.
                Chunk chunk = chunks.computeIfAbsent(key, k -> {
                    Chunk found = island.getChunk(at.chunkX(), at.chunkZ());
                    found.lockWriteLock();
                    return found;
                });
                // The library adds a placeholder handler to signs, heads and banners. A block with a handler sends only the
                // tags the handler names, so the client would see empty signs. Without a handler all of the data is sent.
                chunk.setBlock(at.blockX(), at.blockY(), at.blockZ(), block.handler() == null ? block : block.withHandler(null));
            });
        } finally {
            chunks.values().forEach(Chunk::unlockWriteLock);
        }
        LightingChunk.relight(island, island.getChunks());
        return island;
    }

    private static Schematic read() throws IOException {
        try (InputStream in = Island.class.getResourceAsStream("/map.schem")) {
            if (in == null) throw new IOException("map.schem is missing in the jar; see Build in the README");
            return SchematicReader.sponge().read(in.readAllBytes());
        }
    }

    static List<Walk.Cell> places(InstanceContainer island, int radius) {
        Walk.Ground ground = new Walk.Ground() {
            @Override
            public boolean floor(int x, int y, int z) {
                Block block = block(x, y, z);
                String name = block.key().value();
                return block.isSolid() && NO_FLOOR.stream().noneMatch(name::endsWith);
            }

            @Override
            public boolean free(int x, int y, int z) {
                Block block = block(x, y, z);
                return !block.isSolid() && !block.isLiquid();
            }

            private Block block(int x, int y, int z) {
                return y < 0 || y > 255 || !island.isChunkLoaded(x >> 4, z >> 4) ? Block.AIR : island.getBlock(x, y, z);
            }
        };
        return Walk.reachable(ground, new Walk.Cell(ARRIVAL.blockX(), ARRIVAL.blockY(), ARRIVAL.blockZ()), radius);
    }
}
