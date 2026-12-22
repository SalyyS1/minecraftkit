package io.github.salyys1.seasons.petalrush;

import net.kyori.adventure.bossbar.BossBar;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextDecoration;
import net.minestom.server.entity.Player;
import net.minestom.server.scoreboard.Sidebar;

import java.util.List;

/** What one player sees around the edge of the screen, in that player's language. */
final class View {
    record Line(Component name, Component value) {
    }

    final Player player;
    final Texts texts;
    /** Counts down to the next use of the fan. */
    int fanWait;
    private final BossBar bar = BossBar.bossBar(Component.empty(), 1, BossBar.Color.PINK, BossBar.Overlay.PROGRESS);
    private final Sidebar side;
    private List<Line> shown = List.of();

    View(Player player) {
        this.player = player;
        this.texts = Texts.of(player.getLocale());
        this.side = new Sidebar(texts.text("side.title").color(Effects.PINK).decorate(TextDecoration.BOLD));
        player.showBossBar(bar);
        side.addViewer(player);
    }

    void bar(Component name, float progress) {
        bar.name(name);          // sends nothing when it is the same as before
        bar.progress(progress);
    }

    void board(List<Line> lines) {
        if (lines.equals(shown)) return;
        for (int i = 0; i < Math.max(lines.size(), shown.size()); i++) {
            String id = "line" + i;
            if (i >= lines.size()) {
                side.removeLine(id);
                continue;
            }
            Line line = lines.get(i);
            Sidebar.NumberFormat value = Sidebar.NumberFormat.fixed(line.value());
            if (i >= shown.size()) side.createLine(new Sidebar.ScoreboardLine(id, line.name(), 100 - i, value));
            else if (!line.equals(shown.get(i))) {
                side.updateLineContent(id, line.name());
                side.updateLineNumberFormat(id, value);
            }
        }
        shown = List.copyOf(lines);
    }

    void close() {
        player.hideBossBar(bar);
        side.removeViewer(player);
    }
}
