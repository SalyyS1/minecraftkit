package io.github.salyys1.seasons.seasonquests.ui;

import io.github.salyys1.seasons.common.text.DialogHelper;
import io.github.salyys1.seasons.common.text.MessageManager;
import io.github.salyys1.seasons.seasonquests.player.JournalManager;
import io.github.salyys1.seasons.seasonquests.player.QuestJournal;
import io.github.salyys1.seasons.seasonquests.quest.Quest;
import io.github.salyys1.seasons.seasonquests.quest.QuestBook;
import io.github.salyys1.seasons.seasonquests.quest.QuestLog.Status;
import io.github.salyys1.seasons.seasonquests.quest.QuestObjective;
import io.github.salyys1.seasons.seasonquests.world.NpcSpec;
import io.papermc.paper.registry.data.dialog.ActionButton;
import io.papermc.paper.registry.data.dialog.body.DialogBody;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import net.kyori.adventure.text.Component;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;

/** Conversations with NPCs and the quest log, as native dialogs. */
public final class QuestDialogs {
    private static final int TEXT_WIDTH = 300;
    private static final int WIDE_BUTTON = 200;

    private final QuestBook book;
    private final JournalManager journals;
    private final MessageManager messages;
    private final DialogHelper dialogs;
    private final Map<String, NpcSpec> npcs;
    private final QuestTexts texts;

    public QuestDialogs(QuestBook book, JournalManager journals, MessageManager messages, DialogHelper dialogs, Map<String, NpcSpec> npcs) {
        this.book = book;
        this.journals = journals;
        this.messages = messages;
        this.dialogs = dialogs;
        this.npcs = npcs;
        this.texts = new QuestTexts(messages);
    }

    /** The player clicked an NPC. One quest opens directly; several open as a list. */
    public void openTalk(Player player, String npc) {
        journals.count(player, QuestObjective.Type.TALK, Set.of(npc));
        QuestJournal journal = journals.getJournal(player);
        if (journal == null) {
            messages.send(player, "journal.loading");
            return;
        }
        journals.countItems(player, journal);
        List<Quest> open = new ArrayList<>();
        for (Status status : List.of(Status.READY, Status.AVAILABLE, Status.ACTIVE)) {
            book.getQuestsFrom(npc).stream().filter(quest -> journal.getLog().getStatus(quest) == status).forEach(open::add);
        }
        if (open.size() == 1) {
            showQuest(player, open.getFirst());
            return;
        }
        List<ActionButton> buttons = open.stream().map(quest -> questButton(player, journal, quest)).toList();
        Component greeting = messages.get(player, "npc." + npc + (open.isEmpty() ? ".idle" : ".greeting"));
        DialogHelper.show(player, texts.getNpcName(player, npc), List.of(createSpeech(npc, greeting)), buttons, 1, messages.get(player, "dialog.goodbye"));
    }

    private ActionButton questButton(Player player, QuestJournal journal, Quest quest) {
        String mark = switch (journal.getLog().getStatus(quest)) {
            case READY -> "dialog.mark.ready";
            case AVAILABLE -> quest.daily() ? "dialog.mark.daily" : "dialog.mark.new";
            default -> "dialog.mark.active";
        };
        Component label = messages.get(player, mark, MessageManager.asTag("quest", texts.getName(player, quest)));
        return dialogs.createButton(label, Component.empty(), WIDE_BUTTON, reader -> showQuest(reader, quest));
    }

    private void showQuest(Player player, Quest quest) {
        QuestJournal journal = journals.getJournal(player);
        if (journal == null) {
            return;
        }
        Status status = journal.getLog().getStatus(quest);
        String speech = "quest." + quest.id() + (status == Status.READY ? ".done" : ".text");
        List<DialogBody> body = new ArrayList<>();
        body.add(createSpeech(quest.giver(), messages.get(player, speech)));
        texts.getObjectives(player, journal, quest).forEach(line -> body.add(DialogBody.plainMessage(line, TEXT_WIDTH)));
        body.add(DialogBody.plainMessage(journals.rewardLine(player, quest.petals(), quest.experience()), TEXT_WIDTH));

        List<ActionButton> buttons = new ArrayList<>();
        switch (status) {
            case AVAILABLE -> buttons.add(dialogs.createButton(messages.get(player, "dialog.accept"), Component.empty(),
                    WIDE_BUTTON, reader -> journals.accept(reader, quest)));
            case READY -> buttons.add(dialogs.createButton(messages.get(player, "dialog.hand-in"), Component.empty(),
                    WIDE_BUTTON, reader -> journals.handIn(reader, quest)));
            case ACTIVE -> buttons.add(dialogs.createButton(messages.get(player, "dialog.abandon"), Component.empty(),
                    WIDE_BUTTON, reader -> journals.abandon(reader, quest)));
            default -> { }
        }
        DialogHelper.show(player, texts.getName(player, quest), body, buttons, 1, messages.get(player, "dialog.goodbye"));
    }

    private DialogBody createSpeech(String npc, Component text) {
        return DialogBody.item(ItemStack.of(npcs.get(npc).hand())).showTooltip(false)
                .description(DialogBody.plainMessage(text, TEXT_WIDTH - 40)).build();
    }

    /** The log only informs: quests are handed in at their giver, so the buttons here cannot pay a reward. */
    public void showLog(Player player) {
        QuestJournal journal = journals.getJournal(player);
        if (journal == null) {
            messages.send(player, "journal.loading");
            return;
        }
        List<DialogBody> body = new ArrayList<>();
        body.add(DialogBody.plainMessage(messages.get(player, "log.petals", MessageManager.asTag("petals", journal.getPetals())), TEXT_WIDTH));
        List<ActionButton> buttons = new ArrayList<>();
        for (Quest quest : journals.getActive(journal)) {
            Component block = texts.getName(player, quest);
            for (Component line : texts.getObjectives(player, journal, quest)) {
                block = block.append(Component.newline()).append(line);
            }
            body.add(DialogBody.plainMessage(block, TEXT_WIDTH));
            buttons.add(dialogs.createButton(
                    messages.get(player, "log.abandon", MessageManager.asTag("quest", texts.getName(player, quest))),
                    Component.empty(), WIDE_BUTTON, reader -> {
                        journals.abandon(reader, quest);
                        showLog(reader);
                    }));
        }
        Component daily = messages.get(player, "log.daily");
        for (Quest quest : book.getAll()) {
            Status status = journal.getLog().getStatus(quest);
            if (quest.daily() && (status == Status.AVAILABLE || status == Status.FINISHED)) {
                daily = daily.append(Component.newline()).append(messages.get(player,
                        status == Status.FINISHED ? "log.daily-done" : "log.daily-open",
                        MessageManager.asTag("quest", texts.getName(player, quest)),
                        MessageManager.asTag("npc", texts.getNpcName(player, quest.giver()))));
            }
        }
        body.add(DialogBody.plainMessage(daily, TEXT_WIDTH));
        DialogHelper.show(player, messages.get(player, "log.title"), body, buttons, 1, messages.get(player, "dialog.close"));
    }
}
