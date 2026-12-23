package io.github.salyys1.seasons.seasonquests.quest;

import java.util.List;

/**
 * A quest as written in {@code quests.yml}. Its texts are the messages below {@code quest.<id>}.
 *
 * @param giver NPC that offers the quest and takes it back
 * @param requires quest that must be finished first, or an empty string
 */
public record Quest(
        String id, String giver, boolean daily, String requires, List<QuestObjective> objectives, int petals, int experience) {
}
