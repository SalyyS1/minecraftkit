package io.github.salyys1.seasons.core.logic;

import java.util.Locale;

public enum Season {
    SPRING("Spring", 0xF29BB2),
    SUMMER("Summer", 0x1FA7A0),
    AUTUMN("Autumn", 0xD9662B),
    WINTER("Winter", 0x7FB7E6);

    private final String title;
    private final int color;

    Season(String title, int color) {
        this.title = title;
        this.color = color;
    }

    public String title() {
        return title;
    }

    /** RGB colour, as 0xRRGGBB. */
    public int color() {
        return color;
    }

    public String id() {
        return name().toLowerCase(Locale.ROOT);
    }

    public Season next() {
        return values()[(ordinal() + 1) % values().length];
    }
}
