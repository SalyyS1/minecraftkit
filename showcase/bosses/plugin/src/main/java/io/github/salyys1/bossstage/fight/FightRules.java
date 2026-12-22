package io.github.salyys1.bossstage.fight;

import java.util.List;
import java.util.function.Consumer;
import org.bukkit.configuration.file.FileConfiguration;

/** Numbers from config.yml that every fight uses. */
public record FightRules(String language, double sight, double firstPause, double secondPause, double warning,
        double damage, double resetAfter, Loot loot) {
    /** @param report receives one sentence for every part of the file that cannot be used */
    public static FightRules read(FileConfiguration config, Consumer<String> report) {
        List<Double> pause = config.getDoubleList("fight.pause");
        double first = pause.isEmpty() ? 1.6 : pause.getFirst();
        return new FightRules(config.getString("language", "en"), config.getDouble("fight.sight", 40), first,
                pause.size() > 1 ? pause.get(1) : first, config.getDouble("fight.warning", 1), config.getDouble("fight.damage", 1),
                config.getDouble("fight.reset-after", 20), Loot.read(config.getConfigurationSection("loot"), Loot::item, report));
    }
}
