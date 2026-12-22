package io.github.salyys1.seasons.nmsbridge.v1_21_11;

import io.github.salyys1.seasons.nmsbridge.api.BiomeTinter;
import io.github.salyys1.seasons.nmsbridge.api.ChunkPoint;
import io.netty.buffer.Unpooled;
import java.util.Collection;
import java.util.List;
import java.util.Objects;
import net.minecraft.core.Holder;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.network.protocol.game.ClientboundChunksBiomesPacket;
import net.minecraft.network.protocol.game.ClientboundChunksBiomesPacket.ChunkBiomeData;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.chunk.PalettedContainer;
import net.minecraft.world.level.chunk.PalettedContainerFactory;
import org.bukkit.NamespacedKey;
import org.bukkit.craftbukkit.entity.CraftPlayer;
import org.bukkit.entity.Player;

/**
 * Sends the packet that vanilla uses for {@code /fillbiome}, but to one player and with made-up content.
 * The server runs Mojang names here, although the game jar itself is still obfuscated.
 */
public final class PacketBiomeTinter implements BiomeTinter {

    /** A chunk section stores one biome per 4 x 4 x 4 blocks, so 4 cells in each direction. */
    private static final int CELLS = 4;

    @Override
    public String name() {
        return "biome packets for Minecraft 1.21.11";
    }

    @Override
    public boolean works() {
        return true;
    }

    /** Writes one section the way {@link #show} does and reads it back the way a client does. */
    @Override
    public void selfTest() {
        RegistryAccess registries = MinecraftServer.getServer().registryAccess();
        PalettedContainerFactory containers = PalettedContainerFactory.create(registries);
        Holder<Biome> biome = biome(registries, NamespacedKey.minecraft("snowy_plains"));
        FriendlyByteBuf wire = new FriendlyByteBuf(Unpooled.wrappedBuffer(oneBiome(containers, biome, 1)));
        PalettedContainer<Holder<Biome>> received = containers.createForBiomes();
        received.read(wire);
        if (!received.get(3, 3, 3).equals(biome) || wire.isReadable()) {
            throw new IllegalStateException("biome data does not survive a round trip");
        }
    }

    @Override
    public void show(Player viewer, Collection<ChunkPoint> chunks, NamespacedKey biome) {
        ServerPlayer player = ((CraftPlayer) viewer).getHandle();
        ServerLevel level = player.level();
        byte[] painted = oneBiome(level.palettedContainerFactory(), biome(level.registryAccess(), biome), level.getSectionsCount());
        List<ChunkBiomeData> data = loaded(level, chunks).stream()
                .map(chunk -> new ChunkBiomeData(chunk.getPos(), painted)).toList();
        player.connection.send(new ClientboundChunksBiomesPacket(data));
    }

    @Override
    public void restore(Player viewer, Collection<ChunkPoint> chunks) {
        ServerPlayer player = ((CraftPlayer) viewer).getHandle();
        player.connection.send(ClientboundChunksBiomesPacket.forChunks(loaded(player.level(), chunks)));
    }

    private static List<LevelChunk> loaded(ServerLevel level, Collection<ChunkPoint> chunks) {
        return chunks.stream().map(chunk -> level.getChunkIfLoaded(chunk.x(), chunk.z())).filter(Objects::nonNull).toList();
    }

    private static Holder<Biome> biome(RegistryAccess registries, NamespacedKey key) {
        Identifier id = Identifier.fromNamespaceAndPath(key.getNamespace(), key.getKey());
        return registries.lookupOrThrow(Registries.BIOME).getOrThrow(ResourceKey.create(Registries.BIOME, id));
    }

    /** The biome part of a chunk in which every section holds the same biome, bottom to top. */
    private static byte[] oneBiome(PalettedContainerFactory containers, Holder<Biome> biome, int sections) {
        PalettedContainer<Holder<Biome>> section = containers.createForBiomes();
        for (int x = 0; x < CELLS; x++) {
            for (int y = 0; y < CELLS; y++) {
                for (int z = 0; z < CELLS; z++) {
                    section.set(x, y, z, biome);
                }
            }
        }
        FriendlyByteBuf wire = new FriendlyByteBuf(Unpooled.buffer());
        for (int i = 0; i < sections; i++) {
            section.write(wire, null, i);
        }
        byte[] bytes = new byte[wire.readableBytes()];
        wire.readBytes(bytes);
        return bytes;
    }
}
