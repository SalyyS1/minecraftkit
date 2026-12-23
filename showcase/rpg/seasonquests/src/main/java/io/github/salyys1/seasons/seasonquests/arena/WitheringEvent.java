package io.github.salyys1.seasons.seasonquests.arena;

import io.github.salyys1.seasons.common.fx.DisplaySpawner;
import io.github.salyys1.seasons.common.fx.GroundWarnings;
import io.github.salyys1.seasons.common.fx.ParticleEffects;
import io.github.salyys1.seasons.common.mob.HealthBar;
import io.github.salyys1.seasons.common.mob.MobSpawner;
import io.github.salyys1.seasons.common.mob.MobSpec;
import io.github.salyys1.seasons.common.task.TaskScheduler;
import io.github.salyys1.seasons.common.text.MessageManager;
import io.github.salyys1.seasons.seasonquests.arena.EventRun.Phase;
import io.github.salyys1.seasons.seasonquests.player.JournalManager;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import net.kyori.adventure.bossbar.BossBar;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.minimessage.tag.resolver.TagResolver;
import net.kyori.adventure.title.Title;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.entity.Entity;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Mob;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.entity.EntityDamageByEntityEvent;

/** Runs "The Withering": asks {@link EventRun} what happens next and does it in the world. One run at a time. */
public final class WitheringEvent implements Listener {
    private final ArenaConfig config;
    private final JournalManager journals;
    private final MessageManager messages;
    private final TaskScheduler tasks;
    private final DisplaySpawner stage;
    private final GroundWarnings telegraphs;
    private final MobSpawner mobs;

    private final Map<UUID, BossBar> bars = new HashMap<>();
    private final Set<LivingEntity> enemies = new HashSet<>();
    /** Players who dealt damage. Standing next to a fight does not pay. */
    private final Set<UUID> fighters = new HashSet<>();
    private EventRun run;
    private Location center;
    private LivingEntity boss;
    private int waveSize;

    public WitheringEvent(
            ArenaConfig config, JournalManager journals, MessageManager messages, TaskScheduler tasks, DisplaySpawner stage, GroundWarnings telegraphs, MobSpawner mobs) {
        this.config = config;
        this.journals = journals;
        this.messages = messages;
        this.tasks = tasks;
        this.stage = stage;
        this.telegraphs = telegraphs;
        this.mobs = mobs;
    }

    public boolean hasPlayers(Location arena) {
        return !getLivingPlayers(arena).isEmpty();
    }

    /** Starts a run around the given floor position. Returns false when one is already running. */
    public boolean start(Location arena) {
        if (run != null) {
            return false;
        }
        EventRun started = new EventRun(config.schedule());
        run = started;
        center = arena.clone();
        announce("withering.start", MessageManager.asTag("seconds", started.getSecondsLeft()));
        // Comparing with this run's own object ends the timer after a stop, even if a new run started in the meantime.
        tasks.runTimer(center, 20, step -> run == started && tick());
        return true;
    }

    /** Ends the run and removes everything that belongs to it. */
    public void stop() {
        run = null;
        boss = null;
        clearEnemies();
        fighters.clear();
        bars.forEach(WitheringEvent::hide);
        bars.clear();
    }

    private void clearEnemies() {
        for (LivingEntity enemy : enemies) {
            ParticleEffects.spawnBurst(enemy.getLocation().add(0, 1, 0), Particle.LARGE_SMOKE, 12, 0.3, 0.02);
            enemy.getPassengers().forEach(Entity::remove);
            enemy.remove();
        }
        enemies.clear();
    }

    private boolean tick() {
        enemies.removeIf(enemy -> !enemy.isValid());
        if (run.getPhase() == Phase.BOSS && !boss.isValid()) {
            // The servants fall with their master, so nobody has to hunt the last one before the victory.
            clearEnemies();
        }
        enemies.forEach(this::keepInside);
        Phase started = run.tick(getLivingPlayers(center).size(), enemies.size());
        if (started != null) {
            begin(started);
        }
        if (run == null) {
            return false;
        }
        if (run.getPhase() == Phase.COUNTDOWN && run.getSecondsLeft() <= 3) {
            center.getWorld().playSound(center, Sound.BLOCK_NOTE_BLOCK_BASEDRUM, 2, 0.8f);
        }
        updateBars();
        return true;
    }

    private void begin(Phase phase) {
        switch (phase) {
            case WAVE -> {
                List<ArenaConfig.Group> groups = config.waves().get(run.getWave() - 1);
                waveSize = groups.stream().mapToInt(ArenaConfig.Group::count).sum();
                groups.forEach(group -> spawn(group.mob(), group.count()));
                showTitle("withering.wave", MessageManager.asTag("wave", run.getWave()), MessageManager.asTag("waves", config.waves().size()));
            }
            case BREAK -> announce("withering.break", MessageManager.asTag("seconds", run.getSecondsLeft()));
            case BOSS -> beginBoss();
            case WON -> {
                Location fallen = center.clone();
                Set<UUID> paid = Set.copyOf(fighters);
                showTitle("withering.won");
                HollowGardener.showBloom(fallen, config.radius(), stage, tasks);
                for (Player player : center.getNearbyPlayers(config.radius() + 10)) {
                    if (paid.contains(player.getUniqueId())) {
                        journals.giveReward(player, config.petals(), config.experience(), "withering");
                    }
                }
                stop();
            }
            case LOST -> {
                showTitle("withering.lost");
                stop();
            }
            case COUNTDOWN -> { }
        }
    }

    private void beginBoss() {
        waveSize = 1;
        boss = mobs.spawn(config.boss(), messages.getShared("mob." + config.boss().id()), center);
        enemies.add(boss);
        chooseTarget(boss);
        showTitle("withering.boss");
        new HollowGardener(boss, config.boss().damage(), center, config.radius(), tasks, stage, telegraphs,
                () -> spawn(config.minion(), 3)).start(config.schedule().fightSeconds() * 20);
    }

    /** Spawns in a circle at two thirds of the arena, so nobody gets a mob in the back of the neck. */
    private void spawn(MobSpec mob, int count) {
        double turn = ThreadLocalRandom.current().nextDouble(2 * Math.PI);
        for (int i = 0; i < count; i++) {
            double angle = turn + 2 * Math.PI * i / count;
            double distance = config.radius() * 0.66;
            Location at = center.clone().add(Math.cos(angle) * distance, 0, Math.sin(angle) * distance);
            ParticleEffects.spawnBurst(at.clone().add(0, 1, 0), Particle.LARGE_SMOKE, 20, 0.4, 0.02);
            ParticleEffects.spawnBurst(at.clone().add(0, 1, 0), Particle.PALE_OAK_LEAVES, 16, 0.6, 0);
            LivingEntity enemy = mobs.spawn(mob, messages.getShared("mob." + mob.id()), at);
            enemies.add(enemy);
            chooseTarget(enemy);
        }
    }

    private void chooseTarget(LivingEntity enemy) {
        List<Player> players = getLivingPlayers(center);
        if (enemy instanceof Mob mob && !players.isEmpty()) {
            mob.setTarget(players.get(ThreadLocalRandom.current().nextInt(players.size())));
        }
    }

    /** Knockback can throw a mob out of the arena, and a wave with an unreachable mob would never end. */
    private void keepInside(LivingEntity enemy) {
        Location at = enemy.getLocation();
        double limit = config.radius() + 3;
        double x = at.getX() - center.getX();
        double z = at.getZ() - center.getZ();
        if (x * x + z * z > limit * limit || at.getY() < center.getY() - 4) {
            enemy.teleportAsync(center);
        }
        if (enemy instanceof Mob mob && mob.getTarget() == null) {
            chooseTarget(enemy);
        }
    }

    private List<Player> getLivingPlayers(Location arena) {
        return arena.getNearbyPlayers(config.radius()).stream()
                .filter(player -> !player.isDead() && !player.getGameMode().isInvulnerable()).toList();
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onDamage(EntityDamageByEntityEvent event) {
        // The causing entity is the shooter for an arrow and the caster for a skill.
        if (event.getEntity() instanceof LivingEntity target && enemies.contains(target)
                && event.getDamageSource().getCausingEntity() instanceof Player player) {
            fighters.add(player.getUniqueId());
        }
    }

    private void updateBars() {
        float progress = switch (run.getPhase()) {
            case COUNTDOWN -> (float) run.getSecondsLeft() / config.schedule().countdownSeconds();
            case BREAK -> (float) run.getSecondsLeft() / config.schedule().breakSeconds();
            case BOSS -> boss == null || boss.isDead() ? 0 : (float) (boss.getHealth() / HealthBar.maxHealth(boss));
            default -> (float) enemies.size() / waveSize;
        };
        Set<UUID> near = new HashSet<>();
        for (Player player : center.getNearbyPlayers(config.radius() + 10)) {
            near.add(player.getUniqueId());
            BossBar bar = bars.computeIfAbsent(player.getUniqueId(), id ->
                    BossBar.bossBar(Component.empty(), 1, BossBar.Color.RED, BossBar.Overlay.NOTCHED_10));
            bar.name(getBarTitle(player));
            bar.progress(Math.clamp(progress, 0, 1));
            // Every second, not once: it does nothing for a player who sees it and restores it after a reconnect.
            player.showBossBar(bar);
        }
        bars.entrySet().removeIf(entry -> {
            boolean gone = !near.contains(entry.getKey());
            if (gone) {
                hide(entry.getKey(), entry.getValue());
            }
            return gone;
        });
    }

    private static void hide(UUID id, BossBar bar) {
        Player player = Bukkit.getPlayer(id);
        if (player != null) {
            player.hideBossBar(bar);
        }
    }

    private Component getBarTitle(Player player) {
        return switch (run.getPhase()) {
            case COUNTDOWN -> messages.get(player, "withering.bar.countdown", MessageManager.asTag("seconds", run.getSecondsLeft()));
            case BREAK -> messages.get(player, "withering.bar.break", MessageManager.asTag("seconds", run.getSecondsLeft()));
            case BOSS -> messages.get(player, "mob." + config.boss().id());
            default -> messages.get(player, "withering.bar.wave",
                    MessageManager.asTag("wave", run.getWave()), MessageManager.asTag("count", enemies.size()));
        };
    }

    private void announce(String key, TagResolver... values) {
        center.getNearbyPlayers(config.radius() + 10).forEach(player -> messages.send(player, key, values));
    }

    private void showTitle(String key, TagResolver... values) {
        for (Player player : center.getNearbyPlayers(config.radius() + 10)) {
            player.showTitle(Title.title(messages.get(player, key + ".title", values), messages.get(player, key + ".subtitle", values)));
            player.playSound(player, Sound.EVENT_RAID_HORN, 0.5f, 0.8f);
        }
    }
}
