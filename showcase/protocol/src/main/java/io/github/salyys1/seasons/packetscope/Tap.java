package io.github.salyys1.seasons.packetscope;

import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;

/**
 * Sits next to the vanilla codec, where a packet is one plain frame: a VarInt id and its fields, already
 * decrypted and decompressed. Reads the id and the length and passes the same buffer on.
 *
 * <p>Runs on the event loop of the connection, so the phase needs no lock and nothing here may touch the world.
 */
final class Tap extends ChannelDuplexHandler {

    private final Direction direction;
    private final PacketNames names;
    private final TrafficMeter meter;
    private final PhaseTracker phases;

    Tap(Direction direction, PacketNames names, TrafficMeter meter) {
        this.direction = direction;
        this.names = names;
        this.meter = meter;
        this.phases = new PhaseTracker(direction);
    }

    @Override
    public void channelRead(ChannelHandlerContext context, Object message) throws Exception {
        if (direction == Direction.IN) {
            look(message);
        }
        super.channelRead(context, message);
    }

    @Override
    public void write(ChannelHandlerContext context, Object message, ChannelPromise promise) throws Exception {
        if (direction == Direction.OUT) {
            look(message);
        }
        super.write(context, message, promise);
    }

    private void look(Object message) {
        if (message instanceof ByteBuf frame && frame.isReadable()) {
            String name = names.name(phases.phase(), direction, Frames.peekId(frame));
            phases.passed(name);
            meter.count(new TrafficMeter.Kind(direction, name), frame.readableBytes());
        }
    }
}
