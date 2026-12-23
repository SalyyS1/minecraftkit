package io.github.salyys1.seasons.seasonblades;

import io.github.salyys1.seasons.common.Season;
import io.github.salyys1.seasons.common.config.ConfigReader;
import io.github.salyys1.seasons.common.mob.MobSpec;
import io.github.salyys1.seasons.seasonblades.combat.DamageFormula;
import io.github.salyys1.seasons.seasonblades.progress.LevelCurve;
import io.github.salyys1.seasons.seasonblades.progress.SkillTree;
import io.github.salyys1.seasons.seasonblades.skill.SkillCaster;
import io.github.salyys1.seasons.seasonblades.skill.SkillSpec;
import java.util.EnumMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.bukkit.NamespacedKey;
import org.bukkit.configuration.ConfigurationSection;
import org.bukkit.configuration.InvalidConfigurationException;

/** All settings as one immutable snapshot. A reload builds a new one and swaps it only when every file is valid. */
public record BladesConfig(
        String language, int autosaveTicks, boolean pvp, long comboWindowMillis, int hitstopTicks,
        Mana mana, double criticalChance, DamageFormula formula, LevelCurve levels,
        Map<Season, BladeClass> classes, SkillTree tree, Map<String, MobSpec> mobs) {

    public record Mana(double base, double perLevel, double regenPerSecond, double perMeleeHit) {
    }

    /** @param model item model of the weapon, already chosen by {@code resource-pack-models} */
    public record BladeClass(Season season, NamespacedKey model, double meleePower, List<SkillSpec> skills) {
        public SkillSpec byCombo(String combo) {
            return skills.stream().filter(skill -> skill.combo().equals(combo)).findFirst().orElse(null);
        }

        public Set<String> combos() {
            Set<String> combos = new HashSet<>();
            skills.forEach(skill -> combos.add(skill.combo()));
            return combos;
        }
    }

    public static BladesConfig read(
            ConfigurationSection config, ConfigurationSection classes, ConfigurationSection tree,
            ConfigurationSection mobs) throws InvalidConfigurationException {
        ConfigReader root = new ConfigReader("config.yml", config);
        ConfigReader mana = root.getSection("mana");
        ConfigReader damage = root.getSection("damage");
        ConfigReader levels = root.getSection("levels");
        ConfigReader classRoot = new ConfigReader("classes.yml", classes);
        ConfigReader treeRoot = new ConfigReader("tree.yml", tree);
        ConfigReader mobRoot = new ConfigReader("mobs.yml", mobs);
        BladesConfig result = new BladesConfig(
                root.readText("language"),
                root.readInt("autosave-seconds", 5, 3600) * 20,
                root.readBoolean("pvp", false),
                root.readInt("combo-window-ms", 200, 5000),
                root.readInt("hitstop-ticks", 0, 10),
                new Mana(mana.readDouble("base", 1, 100_000), mana.readDouble("per-level", 0, 1000),
                        mana.readDouble("regen-per-second", 0, 1000), mana.readDouble("per-melee-hit", 0, 1000)),
                damage.readDouble("critical-chance", 0, 1),
                new DamageFormula(damage.readDouble("base", 0, 1000), damage.readDouble("per-level", 0, 10),
                        damage.readDouble("critical-multiplier", 1, 100)),
                new LevelCurve(levels.readInt("max", 1, 1000), levels.readDouble("base", 1, 1_000_000),
                        levels.readDouble("exponent", 0, 4)),
                readClasses(classRoot, root.readBoolean("resource-pack-models", false)),
                SkillTree.read(treeRoot),
                MobSpec.readAll(mobRoot));
        ConfigReader.throwIfInvalid(List.of(root, classRoot, treeRoot, mobRoot));
        return result;
    }

    private static Map<Season, BladeClass> readClasses(ConfigReader root, boolean packModels) {
        Map<Season, BladeClass> classes = new EnumMap<>(Season.class);
        for (Season season : Season.values()) {
            ConfigReader section = root.getSection("classes").getSection(season.id());
            NamespacedKey vanillaModel = model(section, "model");
            NamespacedKey packModel = model(section, "pack-model");
            List<SkillSpec> skills = section.getSections("skills").stream().map(SkillSpec::read).toList();
            if (skills.stream().map(SkillSpec::combo).distinct().count() != skills.size()) {
                section.reject("skills", "uses the same combo twice");
            }
            for (SkillSpec skill : skills) {
                if (!SkillCaster.SKILLS.containsKey(skill.id())) {
                    section.reject("skills." + skill.id(), "is not a skill this plugin knows");
                }
            }
            classes.put(season, new BladeClass(season, packModels ? packModel : vanillaModel, section.readDouble("melee-power", 0, 100), skills));
        }
        return classes;
    }

    private static NamespacedKey model(ConfigReader section, String key) {
        NamespacedKey model = NamespacedKey.fromString(section.readText(key));
        if (model == null) {
            section.reject(key, "must look like 'seasons:spring_blade'");
        }
        return model;
    }

    public SkillSpec skill(String id) {
        return classes.values().stream().flatMap(type -> type.skills().stream())
                .filter(skill -> skill.id().equals(id)).findFirst().orElse(null);
    }
}
