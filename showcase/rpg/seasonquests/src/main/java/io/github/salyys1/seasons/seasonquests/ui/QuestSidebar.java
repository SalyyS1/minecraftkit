package io.github.salyys1.seasons.seasonquests.ui;

import io.github.salyys1.seasons.common.text.MessageManager;
import io.github.salyys1.seasons.seasonquests.player.JournalManager;
import io.github.salyys1.seasons.seasonquests.player.QuestJournal;
import io.github.salyys1.seasons.seasonquests.quest.Quest;
import io.github.salyys1.seasons.seasonquests.quest.QuestLog.Status;
import io.papermc.paper.scoreboard.numbers.NumberFormat;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import net.kyori.adventure.text.Component;
import org.bukkit.Server;
import org.bukkit.entity.Player;
import org.bukkit.scoreboard.Criteria;
import org.bukkit.scoreboard.DisplaySlot;
import org.bukkit.scoreboard.Objective;
import org.bukkit.scoreboard.Score;
import org.bukkit.scoreboard.Scoreboard;

/**
 * The sidebar with up to three active quests. Each player has their own scoreboard, which exists only while there is
 * something to show. Lines use custom score names, so no teams and no colour-code tricks are needed.
 */
public final class QuestSidebar {
    private static final int MAX_QUESTS = 3;
    private static final int MAX_LINES = 15;

    private record Board(Scoreboard scoreboard, Scoreboard before, List<Component> lines) {
    }

    private final Server server;
    private final JournalManager journals;
    private final MessageManager messages;
    private final QuestTexts texts;
    private final Map<UUID, Board> boards = new ConcurrentHashMap<>();

    public QuestSidebar(Server server, JournalManager journals, MessageManager messages) {
        this.server = server;
        this.journals = journals;
        this.messages = messages;
        this.texts = new QuestTexts(messages);
    }

    public void update(Player player) {
        QuestJournal journal = journals.getJournal(player);
        List<Quest> active = journal == null || !journal.isTracked() ? List.of() : journals.getActive(journal);
        if (active.isEmpty()) {
            hide(player);
            return;
        }
        List<Component> lines = getLines(player, journal, active);
        Board board = boards.get(player.getUniqueId());
        if (board != null && board.lines().equals(lines)) {
            return;
        }
        Scoreboard before = board == null ? player.getScoreboard() : board.before();
        Scoreboard scoreboard = board == null ? server.getScoreboardManager().getNewScoreboard() : board.scoreboard();
        draw(player, scoreboard, lines);
        boards.put(player.getUniqueId(), new Board(scoreboard, before, lines));
        if (board == null) {
            player.setScoreboard(scoreboard);
        }
    }

    private List<Component> getLines(Player player, QuestJournal journal, List<Quest> active) {
        List<Component> lines = new ArrayList<>();
        lines.add(messages.get(player, "tracker.petals", MessageManager.asTag("petals", journal.getPetals())));
        for (Quest quest : active.subList(0, Math.min(MAX_QUESTS, active.size()))) {
            lines.add(Component.empty());
            lines.add(texts.getName(player, quest));
            if (journal.getLog().getStatus(quest) == Status.READY) {
                lines.add(messages.get(player, "tracker.return", MessageManager.asTag("npc", texts.getNpcName(player, quest.giver()))));
            } else {
                lines.addAll(texts.getObjectives(player, journal, quest));
            }
        }
        return List.copyOf(lines.subList(0, Math.min(MAX_LINES, lines.size())));
    }

    private void draw(Player player, Scoreboard scoreboard, List<Component> lines) {
        Objective objective = scoreboard.getObjective("quests");
        if (objective == null) {
            objective = scoreboard.registerNewObjective("quests", Criteria.DUMMY, messages.get(player, "tracker.title"));
            objective.numberFormat(NumberFormat.blank());
            objective.setDisplaySlot(DisplaySlot.SIDEBAR);
        }
        for (int i = 0; i < MAX_LINES; i++) {
            String entry = "line" + i;
            if (i < lines.size()) {
                Score score = objective.getScore(entry);
                score.setScore(MAX_LINES - i);
                score.customName(lines.get(i));
            } else {
                scoreboard.resetScores(entry);
            }
        }
    }

    /** Gives back the scoreboard the player had before, unless another plugin replaced ours in the meantime. */
    public void hide(Player player) {
        Board board = boards.remove(player.getUniqueId());
        if (board != null && player.getScoreboard().equals(board.scoreboard())) {
            player.setScoreboard(board.before());
        }
    }

    public void forget(Player player) {
        boards.remove(player.getUniqueId());
    }

    public void clear() {
        server.getOnlinePlayers().forEach(this::hide);
        boards.clear();
    }
}
