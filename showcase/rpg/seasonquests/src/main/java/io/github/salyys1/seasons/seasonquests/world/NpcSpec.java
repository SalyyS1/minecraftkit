package io.github.salyys1.seasons.seasonquests.world;

import io.github.salyys1.seasons.common.Season;
import io.github.salyys1.seasons.common.config.ConfigReader;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.bukkit.Material;

/** How an NPC looks. The name and the greeting are the messages below {@code npc.<id>}. */
public record NpcSpec(String id, Season season, Material hat, Material hand) {
    public static Map<String, NpcSpec> readAll(ConfigReader root) {
        return root.getSections("npcs").stream()
                .map(npc -> new NpcSpec(npc.getId(), npc.readEnum("season", Season.class),
                        npc.has("hat") ? npc.readEnum("hat", Material.class) : null, npc.readEnum("hand", Material.class)))
                .collect(Collectors.toUnmodifiableMap(NpcSpec::id, Function.identity()));
    }
}
