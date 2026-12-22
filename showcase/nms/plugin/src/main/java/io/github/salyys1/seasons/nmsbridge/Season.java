package io.github.salyys1.seasons.nmsbridge;

import java.util.List;
import java.util.Locale;

enum Season {
    SPRING("Spring", 0xF29BB2, "cherry_grove"),
    SUMMER("Summer", 0x1FA7A0, "jungle"),
    AUTUMN("Autumn", 0xD9662B, "wooded_badlands"),
    WINTER("Winter", 0x7FB7E6, "snowy_plains");

    private final String title;
    private final int color;
    private final String vanillaBiome;

    Season(String title, int color, String vanillaBiome) {
        this.title = title;
        this.color = color;
        this.vanillaBiome = vanillaBiome;
    }

    String title() {
        return title;
    }

    /** RGB colour, as 0xRRGGBB. */
    int color() {
        return color;
    }

    String id() {
        return name().toLowerCase(Locale.ROOT);
    }

    /** Biomes that look like this season, best first. The first one needs the Four Seasons map pack. */
    List<String> biomes() {
        return List.of("seasons:" + id(), "minecraft:" + vanillaBiome);
    }
}
