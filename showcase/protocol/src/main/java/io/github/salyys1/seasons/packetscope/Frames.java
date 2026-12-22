package io.github.salyys1.seasons.packetscope;

import io.netty.buffer.ByteBuf;

/** Looks into an encoded packet without moving its reader index, so the next handler finds it untouched. */
final class Frames {

    private static final int MAX_VARINT_BYTES = 5;

    private Frames() {
    }

    /** The packet id at the start of the frame, or -1 if there is no complete VarInt. */
    static int peekId(ByteBuf frame) {
        int id = 0;
        int length = Math.min(frame.readableBytes(), MAX_VARINT_BYTES);
        for (int i = 0; i < length; i++) {
            byte next = frame.getByte(frame.readerIndex() + i);
            id |= (next & 0x7F) << i * 7;
            if (next >= 0) {
                return id;
            }
        }
        return -1;
    }
}
