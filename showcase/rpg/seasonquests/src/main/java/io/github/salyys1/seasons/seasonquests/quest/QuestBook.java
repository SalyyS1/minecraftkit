package io.github.salyys1.seasons.seasonquests.quest;

import io.github.salyys1.seasons.common.config.ConfigReader;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import org.bukkit.Material;

/** Every quest of the server, in file order. */
public final class QuestBook {
    private final Map<String, Quest> quests;
    private final int dailyCount;

    public QuestBook(Collection<Quest> quests, int dailyCount) {
        Map<String, Quest> byId = new LinkedHashMap<>();
        quests.forEach(quest -> byId.put(quest.id(), quest));
        this.quests = Collections.unmodifiableMap(byId);
        this.dailyCount = dailyCount;
    }

    public static QuestBook read(ConfigReader root, Set<String> npcs) {
        List<Quest> quests = new ArrayList<>();
        for (ConfigReader section : root.getSections("quests")) {
            quests.add(readQuest(section, npcs, quests));
        }
        return new QuestBook(quests, root.readInt("daily-count", 0, 50));
    }

    private static Quest readQuest(ConfigReader section, Set<String> npcs, List<Quest> earlier) {
        String giver = section.readText("giver");
        if (!npcs.contains(giver)) {
            section.reject("giver", "must be an NPC from npcs.yml, found '" + giver + "'");
        }
        String requires = section.readText("requires", "");
        if (!requires.isEmpty() && earlier.stream().noneMatch(quest -> quest.id().equals(requires) && !quest.daily())) {
            section.reject("requires", "must be a normal quest that is written above this one, found '" + requires + "'");
        }
        List<QuestObjective> objectives = new ArrayList<>();
        for (String line : section.readTexts("objectives")) {
            QuestObjective objective = parse(line);
            if (objective == null) {
                section.reject("objectives", "must look like 'kill zombie 5', found '" + line + "'");
            } else if (objective.type() == QuestObjective.Type.TALK && !npcs.contains(objective.target())) {
                section.reject("objectives", "talks to an unknown NPC: '" + line + "'");
            } else {
                objectives.add(objective);
            }
        }
        if (objectives.isEmpty()) {
            section.reject("objectives", "needs at least one line");
        }
        return new Quest(section.getId(), giver, section.readBoolean("daily", false), requires, List.copyOf(objectives),
                section.readInt("petals", 0, 1_000_000), section.readInt("experience", 0, 1_000_000));
    }

    /** Reads {@code "<type> <target> [amount]"}. Returns null when the line makes no sense. */
    static QuestObjective parse(String line) {
        String[] words = line.trim().toLowerCase(Locale.ROOT).split("\\s+");
        if (words.length < 2 || words.length > 3 || words.length == 3 && !words[2].matches("[1-9][0-9]{0,5}")) {
            return null;
        }
        for (QuestObjective.Type type : QuestObjective.Type.values()) {
            if (type.name().equalsIgnoreCase(words[0])) {
                boolean unknownItem = type == QuestObjective.Type.COLLECT && Material.matchMaterial(words[1]) == null;
                return unknownItem ? null : new QuestObjective(type, words[1], words.length == 3 ? Integer.parseInt(words[2]) : 1);
            }
        }
        return null;
    }

    /** The quest, or null when the config no longer has it. */
    public Quest get(String id) {
        return quests.get(id);
    }

    public Collection<Quest> getAll() {
        return quests.values();
    }

    public List<Quest> getQuestsFrom(String npc) {
        return quests.values().stream().filter(quest -> quest.giver().equals(npc)).toList();
    }

    /** Today's daily quests. The day is the random seed: everyone gets the same list and a restart changes nothing. */
    public Set<String> dailyOffer(long day) {
        List<String> pool = new ArrayList<>(quests.values().stream().filter(Quest::daily).map(Quest::id).toList());
        // Neighbouring seeds give similar first numbers, so spread them before shuffling.
        Collections.shuffle(pool, new Random(day * 0x9E3779B97F4A7C15L));
        return Set.copyOf(pool.subList(0, Math.min(dailyCount, pool.size())));
    }
}
