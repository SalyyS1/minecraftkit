package io.github.salyys1.seasons.common;

import java.util.Locale;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Color;

/** The four seasons and their two palette colours. */
public enum Season {
    SPRING(0xF29BB2, 0x7FB069),
    SUMMER(0x1FA7A0, 0xF2CC8F),
    AUTUMN(0xD9662B, 0xF2B134),
    WINTER(0x7FB7E6, 0x26365E);

    private final int primary;
    private final int accent;

    Season(int primary, int accent) {
        this.primary = primary;
        this.accent = accent;
    }

    public String id() {
        return name().toLowerCase(Locale.ROOT);
    }

    public Color primary() {
        return Color.fromRGB(primary);
    }

    public Color accent() {
        return Color.fromRGB(accent);
    }

    public TextColor textColor() {
        return TextColor.color(primary);
    }
}
