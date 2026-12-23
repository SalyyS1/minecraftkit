package io.github.salyys1.bossstage;

import io.github.salyys1.bossstage.data.BossReader;
import io.github.salyys1.bossstage.data.BossSpec;
import io.github.salyys1.bossstage.data.IdCheck;
import io.github.salyys1.bossstage.fight.FightRules;
import io.github.salyys1.bossstage.fight.HitApplier;
import io.github.salyys1.bossstage.model.ModelInstaller;
import io.papermc.paper.plugin.lifecycle.event.types.LifecycleEvents;
import java.io.IOException;
import java.io.Reader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.logging.Level;
import java.util.stream.Stream;
import kr.toxicity.model.api.BetterModel;
import org.bukkit.plugin.java.JavaPlugin;

/** Plugin entry: files, command, and the one task that moves everything. */
public final class BossStage extends JavaPlugin {
    private final Map<String, BossSpec> bosses = new TreeMap<>();
    private ModelInstaller installer;
    private Stage stage;
    private FightRules rules;

    /** Runs before any plugin is enabled, so BetterModel finds the models on its first load. */
    @Override
    public void onLoad() {
        installer = new ModelInstaller(getDataPath(), getDataPath().resolveSibling("BetterModel"));
        try {
            installer.unpack(getFile().toPath());
            installer.handOver();
        } catch (IOException failed) {
            getLogger().log(Level.SEVERE, "Could not copy the models to BetterModel", failed);
        }
    }

    @Override
    public void onEnable() {
        saveDefaultConfig();
        stage = new Stage(getLogger());
        readFiles();
        getServer().getPluginManager().registerEvents(new BossListener(stage), this);
        getServer().getScheduler().runTaskTimer(this, stage::tick, 1, 1);
        getLifecycleManager().registerEventHandler(LifecycleEvents.COMMANDS,
                event -> event.registrar().register(new BossCommand(this).build(), "Play bosses and characters"));
    }

    @Override
    public void onDisable() {
        if (stage != null) {
            stage.clear();
        }
    }

    /** Reads the config and the boss files again. A broken file or loot row is skipped and named in the log. */
    void readFiles() {
        reloadConfig();
        rules = FightRules.read(getConfig(), getLogger()::warning);
        bosses.clear();
        Path folder = getDataPath().resolve("bosses");
        IdCheck ids = new IdCheck(HitApplier::particleWorks, HitApplier::soundExists);
        try (Stream<Path> files = Files.list(folder)) {
            for (Path file : files.filter(path -> path.toString().endsWith(".json")).sorted().toList()) {
                try (Reader reader = Files.newBufferedReader(file)) {
                    BossSpec spec = ids.clean(BossReader.read(reader), getLogger()::warning);
                    bosses.put(spec.id(), spec);
                } catch (IOException | RuntimeException broken) {
                    getLogger().warning(file.getFileName() + " was skipped: " + broken.getMessage());
                }
            }
        } catch (IOException failed) {
            getLogger().log(Level.SEVERE, "Could not read " + folder, failed);
        }
        getLogger().info("Bosses ready: " + (bosses.isEmpty() ? "none" : String.join(", ", bosses.keySet())));
    }

    /** Clears the stage, reads everything again and lets BetterModel rebuild its pack when a model changed. */
    void reload(Runnable done) throws IOException {
        stage.clear();
        readFiles();
        if (installer.handOver() == 0) {
            done.run();
            return;
        }
        getServer().getScheduler().runTaskAsynchronously(this, () -> {
            BetterModel.platform().reload();
            getServer().getScheduler().runTask(this, done);
        });
    }

    Map<String, BossSpec> bosses() {
        return bosses;
    }

    /** Models that can stand around as characters: those of ours that are not bosses. */
    List<String> characterModels() {
        return BetterModel.modelKeys().stream().filter(name -> name.startsWith("npc_")).sorted().toList();
    }

    /** Names of the clips of a model, for the suggestions of the command. */
    Collection<String> clipsOf(String model) {
        return BetterModel.model(model).map(found -> found.animations().keySet().stream().sorted().toList()).orElse(List.of());
    }

    Stage stage() {
        return stage;
    }

    FightRules rules() {
        return rules;
    }
}
