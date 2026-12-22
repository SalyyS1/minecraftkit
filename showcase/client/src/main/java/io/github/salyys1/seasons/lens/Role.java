package io.github.salyys1.seasons.lens;

/** What a real block means to a season. Everything the lens must not touch is {@link #OTHER}. */
public enum Role {
    /** Any leaves block. */
    LEAVES,
    /** A full ground block such as grass or moss. */
    GROUND,
    /** Something small without collision that grows on the ground: grass, flowers, petals. */
    PLANT,
    /** The upper half of a two-block plant. */
    PLANT_TOP,
    /** Any other full opaque cube, for example a roof or a plaza floor. */
    CUBE,
    AIR,
    OTHER
}
