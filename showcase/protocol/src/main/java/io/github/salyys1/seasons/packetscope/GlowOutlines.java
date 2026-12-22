package io.github.salyys1.seasons.packetscope;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import net.minecraft.ChatFormatting;
import net.minecraft.network.protocol.Packet;
import net.minecraft.network.protocol.game.ClientGamePacketListener;
import net.minecraft.network.protocol.game.ClientboundBundlePacket;
import net.minecraft.network.protocol.game.ClientboundSetEntityDataPacket;
import net.minecraft.network.protocol.game.ClientboundSetPlayerTeamPacket;
import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.network.syncher.EntityDataSerializers;
import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.scores.PlayerTeam;
import net.minecraft.world.scores.Scoreboard;
import org.bukkit.craftbukkit.entity.CraftEntity;
import org.bukkit.craftbukkit.entity.CraftPlayer;
import org.bukkit.entity.Enemy;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;

/**
 * Outlines around nearby creatures that only one player sees. The server never sets the glowing flag:
 * we send a copy of the real entity flags with one bit added, and a team that exists on this client only,
 * because the outline takes its colour from the team.
 */
final class GlowOutlines {

    private static final double REACH = 32;
    private static final byte GLOWING = 1 << 6;
    /** Entity metadata slot 0: the shared flags (on fire, sneaking, invisible, glowing and so on). */
    private static final EntityDataAccessor<Byte> FLAGS = new EntityDataAccessor<>(0, EntityDataSerializers.BYTE);

    private final Player viewer;
    private final PlayerTeam friends = team("packetscope_friends", ChatFormatting.AQUA);
    private final PlayerTeam enemies = team("packetscope_enemies", ChatFormatting.GOLD);
    private final Map<Integer, Entity> outlined = new HashMap<>();

    GlowOutlines(Player viewer) {
        this.viewer = viewer;
        send(List.of(ClientboundSetPlayerTeamPacket.createAddOrModifyPacket(friends, true),
                ClientboundSetPlayerTeamPacket.createAddOrModifyPacket(enemies, true)));
    }

    private static PlayerTeam team(String name, ChatFormatting color) {
        PlayerTeam team = new PlayerTeam(new Scoreboard(), name);
        team.setColor(color);
        return team;
    }

    /**
     * Call about twice per second. Repeating matters: whenever the server sends the real flags of an entity,
     * for example because it caught fire, the client forgets our bit.
     */
    void refresh() {
        List<Packet<? super ClientGamePacketListener>> packets = new ArrayList<>();
        Set<Integer> near = new HashSet<>();
        for (org.bukkit.entity.Entity candidate : viewer.getNearbyEntities(REACH, REACH, REACH)) {
            // An entity in a real team keeps it, otherwise its name colour and rules would break on this client.
            if (candidate instanceof LivingEntity && viewer.canSee(candidate)
                    && viewer.getScoreboard().getEntityTeam(candidate) == null) {
                Entity entity = ((CraftEntity) candidate).getHandle();
                near.add(entity.getId());
                if (outlined.put(entity.getId(), entity) == null) {
                    packets.add(ClientboundSetPlayerTeamPacket.createPlayerPacket(candidate instanceof Enemy ? enemies : friends,
                            entity.getScoreboardName(), ClientboundSetPlayerTeamPacket.Action.ADD));
                }
                packets.add(flags(entity, GLOWING));
            }
        }
        outlined.entrySet().removeIf(entry -> {
            if (near.contains(entry.getKey())) {
                return false;
            }
            packets.add(flags(entry.getValue(), (byte) 0));
            return true;
        });
        send(packets);
    }

    void remove() {
        List<Packet<? super ClientGamePacketListener>> packets = new ArrayList<>();
        outlined.values().forEach(entity -> packets.add(flags(entity, (byte) 0)));
        packets.add(ClientboundSetPlayerTeamPacket.createRemovePacket(friends));
        packets.add(ClientboundSetPlayerTeamPacket.createRemovePacket(enemies));
        outlined.clear();
        send(packets);
    }

    private static ClientboundSetEntityDataPacket flags(Entity entity, byte extra) {
        byte real = entity.getEntityData().get(FLAGS);
        return new ClientboundSetEntityDataPacket(entity.getId(), List.of(SynchedEntityData.DataValue.create(FLAGS, (byte) (real | extra))));
    }

    /** One bundle: the client applies all of it in the same frame, so no outline appears in the wrong colour first. */
    private void send(List<Packet<? super ClientGamePacketListener>> packets) {
        if (!packets.isEmpty()) {
            ((CraftPlayer) viewer).getHandle().connection.send(new ClientboundBundlePacket(packets));
        }
    }
}
