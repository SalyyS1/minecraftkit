package io.github.salyys1.seasons.seasonquests.quest;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class QuestBookTest {
    private static QuestBook daily(int pool, int count) {
        return new QuestBook(IntStream.range(0, pool)
                .mapToObj(i -> new Quest("q" + i, "mira", true, "", List.of(), 0, 0)).toList(), count);
    }

    @Test
    void everyoneGetsTheSameDailyQuestsOnTheSameDay() {
        for (long day = 20_000; day < 20_050; day++) {
            assertEquals(daily(6, 3).dailyOffer(day), daily(6, 3).dailyOffer(day));
            assertEquals(3, daily(6, 3).dailyOffer(day).size());
        }
    }

    @Test
    void theOfferChangesAndReachesTheWholePool() {
        QuestBook book = daily(6, 3);
        Set<Set<String>> offers = new HashSet<>();
        Set<String> seen = new HashSet<>();
        for (long day = 20_000; day < 20_030; day++) {
            offers.add(book.dailyOffer(day));
            seen.addAll(book.dailyOffer(day));
        }
        assertTrue(offers.size() > 8, "only " + offers.size() + " different days in a month");
        assertEquals(6, seen.size());
    }

    @Test
    void aSmallPoolIsOfferedCompletely() {
        assertEquals(Set.of("q0", "q1"), daily(2, 3).dailyOffer(1));
    }

    @Test
    void readsObjectiveLines() {
        assertEquals(new QuestObjective(QuestObjective.Type.KILL, "zombie", 5), QuestBook.parse("kill zombie 5"));
        assertEquals(new QuestObjective(QuestObjective.Type.TALK, "koa", 1), QuestBook.parse(" Talk  koa "));
    }

    @ParameterizedTest
    @ValueSource(strings = {"", "kill", "kill zombie 0", "kill zombie -1", "kill zombie five", "dance koa", "kill a b c"})
    void refusesLinesThatMakeNoSense(String line) {
        assertNull(QuestBook.parse(line));
    }
}
