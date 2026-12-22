package io.github.salyys1.seasons.packetscope;

import java.util.Locale;

/**
 * @param direction the only direction to show, or null for both
 * @param text      part of the packet name, or an empty string for all
 */
record PacketFilter(Direction direction, String text) {

    static final PacketFilter ALL = new PacketFilter(null, "");

    PacketFilter {
        text = text.toLowerCase(Locale.ROOT);
    }

    boolean accepts(TrafficMeter.Kind kind) {
        return (direction == null || kind.direction() == direction) && kind.name().contains(text);
    }
}
