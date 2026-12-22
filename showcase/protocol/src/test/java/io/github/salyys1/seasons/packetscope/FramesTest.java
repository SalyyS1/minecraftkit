package io.github.salyys1.seasons.packetscope;

import static org.junit.jupiter.api.Assertions.assertEquals;

import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

class FramesTest {

    @Test
    void readsTheIdAndLeavesTheFrameUntouched() {
        ByteBuf frame = Unpooled.wrappedBuffer(new byte[] {99, (byte) 0x83, 0x01, 42});
        frame.readByte();
        assertEquals(131, Frames.peekId(frame));
        assertEquals(1, frame.readerIndex());
        assertEquals(3, frame.readableBytes());
    }

    @Test
    void refusesBrokenIds() {
        assertEquals(-1, Frames.peekId(Unpooled.EMPTY_BUFFER));
        assertEquals(-1, Frames.peekId(Unpooled.wrappedBuffer(new byte[] {(byte) 0x80})));
        assertEquals(-1, Frames.peekId(Unpooled.wrappedBuffer(new byte[] {-1, -1, -1, -1, -1, 1})));
    }
}
