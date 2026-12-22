package io.github.salyys1.seasons.packetscope;

import java.util.EnumMap;
import java.util.HashMap;
import java.util.Map;
import net.minecraft.network.ProtocolInfo;
import net.minecraft.network.protocol.configuration.ConfigurationProtocols;
import net.minecraft.network.protocol.game.GameProtocols;

/**
 * Packet names by phase, direction and id. Asked from the server itself at startup, because the ids are
 * renumbered in almost every Minecraft version and a table in the source code would be wrong next month.
 */
final class PacketNames {

    private final Map<Phase, Map<Direction, Map<Integer, String>>> names = new EnumMap<>(Phase.class);

    PacketNames() {
        read(Phase.PLAY, Direction.OUT, GameProtocols.CLIENTBOUND_TEMPLATE);
        read(Phase.PLAY, Direction.IN, GameProtocols.SERVERBOUND_TEMPLATE);
        read(Phase.CONFIGURATION, Direction.OUT, ConfigurationProtocols.CLIENTBOUND_TEMPLATE);
        read(Phase.CONFIGURATION, Direction.IN, ConfigurationProtocols.SERVERBOUND_TEMPLATE);
    }

    private void read(Phase phase, Direction direction, ProtocolInfo.DetailsProvider protocol) {
        Map<Integer, String> byId = new HashMap<>();
        protocol.details().listPackets((type, id) -> byId.put(id, type.id().getPath()));
        names.computeIfAbsent(phase, key -> new EnumMap<>(Direction.class)).put(direction, byId);
    }

    String name(Phase phase, Direction direction, int id) {
        return names.get(phase).get(direction).getOrDefault(id, "unknown_" + id);
    }

    int count(Phase phase, Direction direction) {
        return names.get(phase).get(direction).size();
    }
}
