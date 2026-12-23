package io.github.salyys1.bossstage.fight;

import io.github.salyys1.bossstage.data.BossSpec;
import java.util.HashSet;
import java.util.Set;
import net.kyori.adventure.bossbar.BossBar;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.entity.Player;

/** Boss bar in the vanilla colour closest to the boss's own, shown to the players in sight. */
final class HealthBar {
    private final BossBar bar;
    private final Set<Player> viewers = new HashSet<>();

    HealthBar(BossSpec spec, String language) {
        Component title = Component.text(spec.name().in(language), TextColor.color(spec.barColor()), TextDecoration.BOLD)
                .append(Component.text("  " + spec.title().in(language), NamedTextColor.GRAY).decoration(TextDecoration.BOLD, false));
        bar = BossBar.bossBar(title, 1, nearest(spec.barColor()), spec.second().at() > 0 ? BossBar.Overlay.NOTCHED_10 : BossBar.Overlay.PROGRESS);
    }

    static BossBar.Color nearest(int rgb) {
        float[] hsb = java.awt.Color.RGBtoHSB(rgb >> 16 & 255, rgb >> 8 & 255, rgb & 255, null);
        float hue = hsb[0] * 360;
        if (hsb[1] < 0.18f) {
            return BossBar.Color.WHITE;
        }
        return hue < 25 || hue >= 345 ? BossBar.Color.RED : hue < 70 ? BossBar.Color.YELLOW : hue < 165 ? BossBar.Color.GREEN
                : hue < 250 ? BossBar.Color.BLUE : hue < 295 ? BossBar.Color.PURPLE : BossBar.Color.PINK;
    }

    void update(double share, Iterable<Player> near) {
        bar.progress((float) Math.clamp(share, 0, 1));
        Set<Player> now = new HashSet<>();
        near.forEach(now::add);
        viewers.stream().filter(player -> !now.contains(player)).forEach(player -> player.hideBossBar(bar));
        now.stream().filter(player -> !viewers.contains(player)).forEach(player -> player.showBossBar(bar));
        viewers.clear();
        viewers.addAll(now);
    }

    void hide() {
        viewers.forEach(player -> player.hideBossBar(bar));
        viewers.clear();
    }
}
