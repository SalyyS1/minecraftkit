package io.github.salyys1.seasons.packetscope;

import io.netty.channel.Channel;
import io.netty.channel.ChannelPipeline;
import net.minecraft.network.HandlerNames;
import org.bukkit.craftbukkit.entity.CraftPlayer;
import org.bukkit.entity.Player;

/**
 * Puts two taps into a pipeline and takes them out again.
 *
 * <pre>
 * from the client:  splitter, decompress, [packetscope_in], decoder, ..., packet_handler
 * to the client:    packet_handler, ..., encoder, [packetscope_out], compress, prepender
 * </pre>
 *
 * Both changes run on the event loop of the connection. There no packet can pass at the same moment.
 */
final class Taps {

    private static final String IN = "packetscope_in";
    private static final String OUT = "packetscope_out";

    private Taps() {
    }

    static void install(Player player, PacketNames names, TrafficMeter meter) {
        Channel channel = channel(player);
        channel.eventLoop().execute(() -> {
            ChannelPipeline pipeline = channel.pipeline();
            remove(pipeline);
            // While the phase changes, vanilla swaps these names for a moment. Then there is nothing to stand next to.
            if (pipeline.get(HandlerNames.DECODER) != null && pipeline.get(HandlerNames.ENCODER) != null) {
                pipeline.addBefore(HandlerNames.DECODER, IN, new Tap(Direction.IN, names, meter));
                pipeline.addBefore(HandlerNames.ENCODER, OUT, new Tap(Direction.OUT, names, meter));
            }
        });
    }

    static void uninstall(Player player) {
        Channel channel = channel(player);
        channel.eventLoop().execute(() -> remove(channel.pipeline()));
    }

    private static void remove(ChannelPipeline pipeline) {
        for (String name : new String[] {IN, OUT}) {
            if (pipeline.get(name) != null) {
                pipeline.remove(name);
            }
        }
    }

    private static Channel channel(Player player) {
        return ((CraftPlayer) player).getHandle().connection.connection.channel;
    }
}
