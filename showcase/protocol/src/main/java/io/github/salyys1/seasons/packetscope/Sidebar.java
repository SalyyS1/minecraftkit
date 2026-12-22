package io.github.salyys1.seasons.packetscope;

import io.papermc.paper.scoreboard.numbers.NumberFormat;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Bukkit;
import org.bukkit.entity.Player;
import org.bukkit.scoreboard.Criteria;
import org.bukkit.scoreboard.DisplaySlot;
import org.bukkit.scoreboard.Objective;
import org.bukkit.scoreboard.Score;
import org.bukkit.scoreboard.Scoreboard;

/** Live list at the right edge of the screen, on a scoreboard of its own so nobody else sees it. */
final class Sidebar {

    static final int ROWS = 10;
    private static final TextColor IN = TextColor.color(0xF2B134);
    private static final TextColor OUT = TextColor.color(0x7FB7E6);

    private record Line(Component left, Component right) {
    }

    private final Map<Integer, Line> shown = new HashMap<>();
    private final Player viewer;
    private final Scoreboard before;
    private final Scoreboard board = Bukkit.getScoreboardManager().getNewScoreboard();
    private final Objective list = board.registerNewObjective("packets", Criteria.DUMMY,
            Component.text("PacketScope", TextColor.color(0xF29BB2)));

    Sidebar(Player viewer) {
        this.viewer = viewer;
        this.before = viewer.getScoreboard();
        list.setDisplaySlot(DisplaySlot.SIDEBAR);
        viewer.setScoreboard(board);
    }

    void show(TrafficMeter meter, PacketFilter filter) {
        List<TrafficMeter.Rate> top = meter.top(filter, ROWS);
        line(ROWS + 3, Component.text(Readable.graph(meter.history()), NamedTextColor.WHITE), Component.empty());
        line(ROWS + 2, name(meter.total(Direction.OUT)), numbers(meter.total(Direction.OUT)));
        line(ROWS + 1, name(meter.total(Direction.IN)), numbers(meter.total(Direction.IN)));
        for (int i = 0; i < ROWS; i++) {
            if (i < top.size()) {
                line(ROWS - i, name(top.get(i)), numbers(top.get(i)));
            } else {
                clear(ROWS - i);
            }
        }
    }

    /**
     * The score sorts the lines; the player sees only the two texts. A line that did not change is not sent
     * again, because every line is a packet and would show up in our own list.
     */
    private void line(int position, Component left, Component right) {
        Line line = new Line(left, right);
        if (line.equals(shown.put(position, line))) {
            return;
        }
        Score score = list.getScore(entry(position));
        score.setScore(position);
        score.customName(left);
        score.numberFormat(NumberFormat.fixed(right));
    }

    private void clear(int position) {
        if (shown.remove(position) != null) {
            board.resetScores(entry(position));
        }
    }

    private static String entry(int position) {
        return "line" + position;
    }

    private static Component name(TrafficMeter.Rate rate) {
        Direction direction = rate.kind().direction();
        return Component.text(direction.arrow() + " " + rate.kind().name() + "  ", direction == Direction.IN ? IN : OUT);
    }

    private static Component numbers(TrafficMeter.Rate rate) {
        return Component.text(Readable.perSecond(rate.packetsPerSecond()) + " ", NamedTextColor.WHITE)
                .append(Component.text(Readable.bytes(rate.bytesPerSecond()), NamedTextColor.GRAY));
    }

    void remove() {
        viewer.setScoreboard(before);
    }
}
