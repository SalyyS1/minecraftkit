package io.github.salyys1.seasons.seasonquests.ui;

import io.github.salyys1.seasons.common.text.MessageManager;
import io.github.salyys1.seasons.seasonquests.player.QuestJournal;
import io.github.salyys1.seasons.seasonquests.quest.Quest;
import io.github.salyys1.seasons.seasonquests.quest.QuestObjective;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Material;
import org.bukkit.entity.EntityType;
import org.bukkit.entity.Player;

/** Words for quests and objectives, shared by the dialogs and the sidebar. */
final class QuestTexts {
    private static final TextColor OPEN = TextColor.color(0xFFF8EC);
    private static final TextColor DONE = TextColor.color(0x7FB069);

    private final MessageManager messages;

    QuestTexts(MessageManager messages) {
        this.messages = messages;
    }

    Component getName(Player viewer, Quest quest) {
        return messages.get(viewer, "quest." + quest.id() + ".name");
    }

    Component getNpcName(Player viewer, String id) {
        return messages.get(viewer, "npc." + id + ".name");
    }

    /** One line per objective, for example "Defeat Zombie 3/5". */
    List<Component> getObjectives(Player viewer, QuestJournal journal, Quest quest) {
        List<Component> lines = new ArrayList<>();
        for (int i = 0; i < quest.objectives().size(); i++) {
            QuestObjective objective = quest.objectives().get(i);
            int progress = journal.getLog().getProgress(quest, i);
            boolean done = progress >= objective.amount();
            lines.add(messages.get(viewer, "objective." + objective.type().name().toLowerCase(Locale.ROOT),
                            MessageManager.asTag("target", getTarget(viewer, objective)),
                            MessageManager.asTag("progress", progress), MessageManager.asTag("amount", objective.amount()))
                    .colorIfAbsent(done ? DONE : OPEN));
        }
        return lines;
    }

    private Component getTarget(Player viewer, QuestObjective objective) {
        return switch (objective.type()) {
            case TALK -> getNpcName(viewer, objective.target());
            case REACH -> messages.get(viewer, "place." + objective.target());
            // Vanilla names come from the client, so they are already in the player's language.
            case COLLECT -> Component.translatable(Material.matchMaterial(objective.target()));
            case KILL -> messages.has("mob." + objective.target())
                    ? messages.get(viewer, "mob." + objective.target())
                    : Arrays.stream(EntityType.values())
                            .filter(type -> type.name().equalsIgnoreCase(objective.target())).findFirst()
                            .<Component>map(Component::translatable)
                            .orElse(Component.text(objective.target()));
        };
    }
}
