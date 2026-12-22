package io.github.salyys1.seasons.packetscope;

enum Direction {
    /** Client to server. */
    IN("▲"),
    /** Server to client. */
    OUT("▼");

    private final String arrow;

    Direction(String arrow) {
        this.arrow = arrow;
    }

    String arrow() {
        return arrow;
    }
}
