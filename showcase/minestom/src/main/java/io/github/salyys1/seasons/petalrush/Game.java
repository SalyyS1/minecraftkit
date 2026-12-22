package io.github.salyys1.seasons.petalrush;

import net.kyori.adventure.key.Key;
import net.kyori.adventure.sound.Sound;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextDecoration;
import net.minestom.server.ServerProcess;
import net.minestom.server.component.DataComponents;
import net.minestom.server.coordinate.Point;
import net.minestom.server.coordinate.Pos;
import net.minestom.server.coordinate.Vec;
import net.minestom.server.dialog.Dialog;
import net.minestom.server.entity.Entity;
import net.minestom.server.entity.EntityType;
import net.minestom.server.entity.EquipmentSlot;
import net.minestom.server.entity.GameMode;
import net.minestom.server.entity.LivingEntity;
import net.minestom.server.entity.Player;
import net.minestom.server.entity.PlayerSkin;
import net.minestom.server.entity.metadata.avatar.MannequinMeta;
import net.minestom.server.event.entity.EntityAttackEvent;
import net.minestom.server.event.inventory.InventoryPreClickEvent;
import net.minestom.server.event.item.ItemDropEvent;
import net.minestom.server.event.player.PlayerBlockBreakEvent;
import net.minestom.server.event.player.PlayerBlockPlaceEvent;
import net.minestom.server.event.player.PlayerCustomClickEvent;
import net.minestom.server.event.player.PlayerDisconnectEvent;
import net.minestom.server.event.player.PlayerEntityInteractEvent;
import net.minestom.server.event.player.PlayerSpawnEvent;
import net.minestom.server.event.player.PlayerSwapItemEvent;
import net.minestom.server.event.player.PlayerUseItemEvent;
import net.minestom.server.instance.InstanceContainer;
import net.minestom.server.item.ItemStack;
import net.minestom.server.item.Material;
import net.minestom.server.item.component.UseCooldown;
import net.minestom.server.network.packet.server.play.SetCooldownPacket;
import net.minestom.server.network.player.ResolvableProfile;
import net.minestom.server.particle.Particle;
import net.minestom.server.sound.SoundEvent;
import net.minestom.server.timer.TaskSchedule;

import java.io.IOException;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.UUID;

/**
 * Connects the rules in {@link Round} with players, blossoms and foxes.
 * <p>
 * Joining and leaving can arrive on other threads than the tick, so every entry point takes the lock of this object.
 */
final class Game {
    static final Key READY = Key.key("petalrush:ready");
    private static final String FAN = "petalrush:fan";
    private static final int FAN_WAIT = 4 * Round.TICKS, GOLDEN_EVERY = 15;
    private static final int ABYSS = 25;
    private static final double REACH = 1.5;

    private final ServerProcess server;
    private final InstanceContainer island;
    private final Config config;
    private final Round round;
    private final List<Walk.Cell> places;
    private final Random random;
    private final Map<UUID, View> views = new LinkedHashMap<>();
    private final List<Blossom> blossoms = new ArrayList<>();
    private final List<Fox> foxes = new ArrayList<>();
    private final Map<Texts, Dialog> welcome = new EnumMap<>(Texts.class);
    private final Entity mira;

    Game(ServerProcess server, InstanceContainer island, Config config, Random random) throws IOException {
        this.server = server;
        this.island = island;
        this.config = config;
        this.random = random;
        this.round = new Round(config.times());
        this.places = Island.places(island, config.radius());
        if (places.size() < 50) throw new IllegalStateException("the map has only " + places.size() + " places for blossoms around the start");
        for (Texts language : Texts.values()) {
            welcome.put(language, Vanilla.read(server, Dialog.REGISTRY_CODEC, "/dialogs/welcome_" + language.id() + ".json"));
        }
        this.mira = mira();

        // Children of the instance: these events only come from this island.
        var events = island.eventNode();
        events.addListener(PlayerSpawnEvent.class, e -> join(e.getPlayer()));
        events.addListener(EntityAttackEvent.class, e -> {
            if (e.getEntity() instanceof Player player) hit(player, e.getTarget());
        });
        events.addListener(PlayerUseItemEvent.class, e -> {
            if (FAN.equals(e.getItemStack().get(DataComponents.USE_COOLDOWN, new UseCooldown(1, null)).cooldownGroup())) dash(e.getPlayer());
        });
        events.addListener(PlayerEntityInteractEvent.class, e -> {
            if (e.getTarget() == mira) menu(e.getPlayer());
        });
        events.addListener(PlayerCustomClickEvent.class, e -> {
            if (e.getKey().equals(READY)) ready(e.getPlayer());
        });
        events.addListener(PlayerBlockBreakEvent.class, e -> e.setCancelled(true));
        events.addListener(PlayerBlockPlaceEvent.class, e -> e.setCancelled(true));
        events.addListener(ItemDropEvent.class, e -> e.setCancelled(true));
        events.addListener(PlayerSwapItemEvent.class, e -> e.setCancelled(true));
        events.addListener(InventoryPreClickEvent.class, e -> e.setCancelled(true));
        server.eventHandler().addListener(PlayerDisconnectEvent.class, e -> leave(e.getPlayer()));
        island.scheduler().scheduleTask(this::tick, TaskSchedule.nextTick(), TaskSchedule.nextTick());
    }

    private Entity mira() {
        LivingEntity entity = new LivingEntity(EntityType.MANNEQUIN);
        entity.setNoGravity(true);
        entity.editEntityMeta(MannequinMeta.class, meta -> {
            meta.setProfile(new ResolvableProfile(ResolvableProfile.Partial.EMPTY, new PlayerSkin.Patch(Key.key("entity/player/slim/ari"), null, null, true)));
            meta.setImmovable(true);
            meta.setDescription(Component.text("Petal Rush", NamedTextColor.GRAY));
        });
        entity.set(DataComponents.CUSTOM_NAME, Component.text("Mira", Effects.GOLD));
        entity.setCustomNameVisible(true);
        entity.setEquipment(EquipmentSlot.CHESTPLATE, ItemStack.of(Material.LEATHER_CHESTPLATE).with(DataComponents.DYED_COLOR, new net.minestom.server.color.Color(0x7FB069)));
        entity.setEquipment(EquipmentSlot.LEGGINGS, ItemStack.of(Material.LEATHER_LEGGINGS).with(DataComponents.DYED_COLOR, new net.minestom.server.color.Color(0x3F5834)));
        entity.setEquipment(EquipmentSlot.MAIN_HAND, ItemStack.of(Material.PINK_TULIP));
        Pos at = Island.ARRIVAL.add(3, 0, -4);
        entity.setInstance(island, at.withLookAt(Island.ARRIVAL.add(0, 0, 0)).withPitch(0));
        return entity;
    }

    Round round() {
        return round;
    }

    List<Blossom> blossoms() {
        return List.copyOf(blossoms);
    }

    List<Fox> foxes() {
        return List.copyOf(foxes);
    }

    // ------------------------------------------------------------------ players

    synchronized void join(Player player) {
        if (views.containsKey(player.getUuid())) return;
        View view = new View(player);
        views.put(player.getUuid(), view);
        round.join(player.getUuid());
        player.setGameMode(GameMode.ADVENTURE);
        player.setHeldItemSlot((byte) 0);
        player.getInventory().setItemStack(0, fan(view.texts));
        tell("joined", player.getUsername());
        menu(player);
        refresh();
    }

    synchronized void leave(Player player) {
        View view = views.remove(player.getUuid());
        if (view == null) return;
        view.close();
        round.leave(player.getUuid());
        tell("left", player.getUsername());
        refresh();
    }

    /** A place on the plaza, not inside somebody else. */
    Pos arrival() {
        return Island.ARRIVAL.add(random.nextInt(-4, 5), 0, random.nextInt(0, 4));
    }

    private ItemStack fan(Texts texts) {
        ItemStack fan = ItemStack.of(Material.FEATHER)
                .with(DataComponents.ITEM_NAME, texts.text("fan").color(Effects.PINK))
                .with(DataComponents.LORE, List.of(Effects.gray(texts.text("fan.hint")).decoration(TextDecoration.ITALIC, false)))
                .with(DataComponents.USE_COOLDOWN, new UseCooldown(FAN_WAIT / (float) Round.TICKS, FAN));
        return config.packs() ? fan.with(DataComponents.ITEM_MODEL, "seasons:petal_fan") : fan;
    }

    synchronized void menu(Player player) {
        View view = views.get(player.getUuid());
        if (view != null) player.showDialog(welcome.get(view.texts));
    }

    /** A client can send this click at any time and as often as it likes; the rules decide whether it counts. */
    synchronized void ready(Player player) {
        View view = views.get(player.getUuid());
        if (view == null) return;
        player.closeDialog();                       // dialogs of the kit stay open until the server closes them
        if (round.ready(player.getUuid())) {
            views.values().forEach(v -> v.player.sendMessage(v.texts.text("ready", round.readyCount(), round.presentCount()).color(Effects.LEAF)));
            sound(player, SoundEvent.ENTITY_EXPERIENCE_ORB_PICKUP, 1.2f);
            refresh();
        } else {
            player.sendMessage(view.texts.text(round.phase() == Round.Phase.LOBBY ? "ready.already" : "ready.late").color(NamedTextColor.GRAY));
        }
    }

    synchronized void dash(Player player) {
        View view = views.get(player.getUuid());
        if (view == null || view.fanWait > 0) return;
        view.fanWait = FAN_WAIT;
        Vec ahead = player.getPosition().direction().withY(0);
        // Straight up or down has no direction along the ground.
        Vec push = ahead.isZero() ? Vec.ZERO : ahead.normalize().mul(24);
        player.setVelocity(push.withY(8));                                  // blocks per second
        player.sendPacket(new SetCooldownPacket(FAN, FAN_WAIT));
        island.playSound(Sound.sound(SoundEvent.ENTITY_BREEZE_SHOOT, Sound.Source.PLAYER, 0.6f, 1.4f), player.getPosition());
        Effects.particles(island, Particle.CHERRY_LEAVES, player.getPosition().add(0, 0.6, 0), 0.4, 0.05f, 24);
        Effects.ring(island, player.getPosition(), Effects.PINK, 5);
    }

    synchronized void hit(Player attacker, Entity target) {
        View by = views.get(attacker.getUuid());
        if (by == null || !round.racing(attacker.getUuid())) return;
        int lost;
        if (target instanceof Fox fox) {
            lost = fox.hit(attacker.getPosition().direction().withY(0).mul(9).withY(6));
        } else if (target instanceof Player victim && views.containsKey(victim.getUuid())) {
            lost = round.shake(victim.getUuid());
            double yaw = Math.toRadians(attacker.getPosition().yaw());
            victim.takeKnockback(0.45f, Math.sin(yaw), -Math.cos(yaw));
            if (lost > 0) victim.sendMessage(views.get(victim.getUuid()).texts.text("shake.victim", attacker.getUsername(), lost).color(Effects.PINK));
        } else {
            return;
        }
        attacker.sendActionBar(lost > 0 ? by.texts.text("shake.hit", lost).color(Effects.PINK) : Effects.gray(by.texts.text("shake.nothing")));
        island.playSound(Sound.sound(SoundEvent.ENTITY_PLAYER_ATTACK_SWEEP, Sound.Source.PLAYER, 0.8f, 1.2f), target.getPosition());
        scatter(target.getPosition(), lost);
        if (lost > 0) refresh();
    }

    // ------------------------------------------------------------------ the course of a round

    private synchronized void tick() {
        Round.Change change = round.tick();
        views.values().forEach(view -> view.fanWait = Math.max(0, view.fanWait - 1));
        if (change == Round.Change.PHASE) phase();
        else if (change == Round.Change.SECOND) second(round.secondsLeft());
        if (round.phase() == Round.Phase.PLAYING) play();
        for (View view : views.values()) {
            if (view.player.getPosition().y() < ABYSS) fell(view);
            view.bar(barText(view.texts), round.waiting() ? 1 : round.shareLeft());
        }
        if (change != Round.Change.NONE) refresh();
    }

    private void phase() {
        switch (round.phase()) {
            case LOBBY -> {
                clear();
                views.values().forEach(view -> menu(view.player));
            }
            case COUNTDOWN -> {
                views.values().forEach(view -> {
                    view.player.closeDialog();
                    Effects.wipe(view.player);
                });
                // The start ring is set while blossoms cover the screen.
                island.scheduler().scheduleTask(this::line, TaskSchedule.tick(Effects.COVERED), TaskSchedule.stop());
            }
            case PLAYING -> {
                for (int i = 0; i < wanted(); i++) grow(1);
                for (int i = 0; i < config.foxes(); i++) {
                    Fox fox = new Fox();
                    fox.setInstance(island, middle(place(8)));
                    foxes.add(fox);
                }
                views.values().forEach(view -> {
                    Effects.title(view.player, Effects.shine(view.texts.text("go")), view.texts.text("go.hint").color(Effects.PAPER), 2, 25, 12);
                    sound(view.player, SoundEvent.ENTITY_PLAYER_LEVELUP, 1.4f);
                });
            }
            case RESULT -> {
                clear();
                ceremony();
            }
        }
    }

    private void second(int left) {
        switch (round.phase()) {
            case COUNTDOWN -> {
                if (left > 3) return;
                views.values().forEach(view -> {
                    Effects.title(view.player, Component.text(left, left == 1 ? Effects.GOLD : Effects.PINK), Component.empty(), 2, 14, 6);
                    sound(view.player, SoundEvent.BLOCK_NOTE_BLOCK_CHIME, 1f);
                });
            }
            case PLAYING -> {
                int gone = config.times().playing() - left;
                if (gone % GOLDEN_EVERY == GOLDEN_EVERY - 5 && left > 5) {
                    Blossom golden = grow(Blossom.GOLDEN);
                    Effects.ring(island, golden.getPosition(), Effects.GOLD, 12);
                    views.values().forEach(view -> {
                        view.player.sendActionBar(Effects.shine(view.texts.text("golden")));
                        sound(view.player, SoundEvent.BLOCK_AMETHYST_BLOCK_CHIME, 0.8f);
                    });
                }
                if (left == 30) views.values().forEach(view -> view.player.sendMessage(view.texts.text("hurry").color(Effects.GOLD)));
                if (left <= 5) views.values().forEach(view -> sound(view.player, SoundEvent.BLOCK_NOTE_BLOCK_HAT, 1f));
            }
            case RESULT -> {
                if (left == 2) views.values().forEach(view -> Effects.wipe(view.player));
                List<Round.Standing> best = round.standings();
                if (left > 3 && !best.isEmpty() && views.get(best.getFirst().player()) instanceof View winner) {
                    Effects.particles(island, Particle.FIREWORK, winner.player.getPosition().add(0, 2.4, 0), 0.5, 0.12f, 30);
                    Effects.particles(island, Particle.CHERRY_LEAVES, winner.player.getPosition().add(0, 3, 0), 1.2, 0.05f, 30);
                }
            }
            case LOBBY -> {
            }
        }
    }

    private void play() {
        boolean changed = false;
        for (Blossom blossom : List.copyOf(blossoms)) {
            if (!blossom.ripe()) continue;
            for (View view : views.values()) {
                if (!round.racing(view.player.getUuid()) || !blossom.within(view.player.getPosition(), REACH)) continue;
                round.collect(view.player.getUuid(), blossom.worth());
                view.player.sendActionBar(Component.text("+" + blossom.worth() + " \u273f", blossom.worth() > 1 ? Effects.GOLD : Effects.PINK));
                sound(view.player, blossom.worth() > 1 ? SoundEvent.ENTITY_PLAYER_LEVELUP : SoundEvent.ENTITY_ITEM_PICKUP, blossom.worth() > 1 ? 1.8f : 1.5f);
                take(blossom);
                changed = true;
                break;
            }
        }
        for (Fox fox : foxes) {
            if (fox.getPosition().y() < ABYSS) fox.teleport(middle(place(0)));
            Blossom meal = fox.think(blossoms);
            if (meal == null) continue;
            take(meal);
            island.playSound(Sound.sound(SoundEvent.ENTITY_FOX_EAT, Sound.Source.NEUTRAL, 1f, 1f), fox.getPosition());
        }
        while (blossoms.size() < wanted()) grow(1);
        if (changed) refresh();
    }

    private int wanted() {
        return 10 + 3 * round.standings().size() + 2 * config.foxes();
    }

    private void take(Blossom blossom) {
        Effects.particles(island, Particle.CHERRY_LEAVES, blossom.getPosition().add(0, 0.6, 0), 0.3, 0.02f, 8);
        blossoms.remove(blossom);
        blossom.remove();
    }

    private Blossom grow(int worth) {
        return grow(worth, middle(place(6)));
    }

    private Blossom grow(int worth, Pos at) {
        Blossom blossom = new Blossom(worth, config.packs());
        blossom.setInstance(island, at);
        blossoms.add(blossom);
        return blossom;
    }

    /** Lost blossoms land on places near by where a player can stand. */
    private void scatter(Point around, int count) {
        List<Walk.Cell> near = new ArrayList<>(places.stream().filter(c -> around.distance(c.x() + 0.5, c.y(), c.z() + 0.5) < 4.5).toList());
        java.util.Collections.shuffle(near, random);
        near.stream().limit(count).forEach(c -> grow(1, middle(c)));
    }

    /** A random place, if possible with some distance to the other blossoms. */
    private Walk.Cell place(double distance) {
        Walk.Cell at = places.get(random.nextInt(places.size()));
        for (int i = 0; i < 20; i++) {
            Pos middle = middle(at);
            if (blossoms.stream().noneMatch(b -> b.getPosition().distance(middle) < distance)) break;
            at = places.get(random.nextInt(places.size()));
        }
        return at;
    }

    private static Pos middle(Walk.Cell cell) {
        return new Pos(cell.x() + 0.5, cell.y(), cell.z() + 0.5);
    }

    private void clear() {
        blossoms.forEach(Entity::remove);
        blossoms.clear();
        foxes.forEach(Entity::remove);
        foxes.clear();
    }

    private synchronized void line() {
        int i = 0;
        for (View view : views.values()) {
            // Rows of up to eight along the plaza, everybody looks at the island.
            int row = i / 8, inRow = Math.min(8, views.size() - row * 8);
            double x = (i++ % 8 - (inRow - 1) / 2.0) * 1.2;
            view.player.teleport(Island.ARRIVAL.add(x, 0, row * 1.2));
        }
    }

    private void fell(View view) {
        int lost = round.fall(view.player.getUuid());
        view.player.setVelocity(Vec.ZERO);
        view.player.teleport(arrival());
        if (lost > 0) view.player.sendMessage(view.texts.text("fall", lost).color(NamedTextColor.GRAY));
        refresh();
    }

    private void ceremony() {
        List<Round.Standing> table = round.standings();
        if (table.isEmpty()) return;
        Round.Standing first = table.getFirst();
        boolean tie = table.size() > 1 && table.get(1).place() == 1;
        for (View view : views.values()) {
            Texts texts = view.texts;
            Round.Standing own = table.stream().filter(s -> s.player().equals(view.player.getUuid())).findFirst().orElse(null);
            Component title, hint;
            if (table.size() == 1) {
                Round.Medal medal = round.medal(first.score());
                title = texts.text("solo." + medal.name().toLowerCase());
                hint = texts.text("solo.hint", first.score());
            } else {
                boolean won = own != null && own.place() == 1;
                title = won ? texts.text(tie ? "tie.title" : "win.title") : texts.text("lose.title", name(first.player()));
                hint = own == null || won ? texts.text("win.hint", first.score()) : texts.text("lose.hint", own.place(), own.score());
            }
            Effects.title(view.player, Effects.shine(title), hint.color(Effects.PAPER), 6, 80, 15);
            sound(view.player, SoundEvent.UI_TOAST_CHALLENGE_COMPLETE, 1f);
            view.player.sendMessage(texts.text("table").color(Effects.GOLD));
            for (Round.Standing standing : table) {
                view.player.sendMessage(Component.text("  " + standing.place() + ". " + name(standing.player()) + "  ", Effects.PAPER).append(Blossom.symbol(standing.score())));
            }
        }
    }

    // ------------------------------------------------------------------ what players read

    private final Map<UUID, String> names = new LinkedHashMap<>();

    /** Also for somebody who left during the ceremony. */
    private String name(UUID player) {
        View view = views.get(player);
        if (view != null) names.put(player, view.player.getUsername());
        return names.getOrDefault(player, "?");
    }

    private Component barText(Texts texts) {
        String time = "%d:%02d".formatted(round.secondsLeft() / 60, round.secondsLeft() % 60);
        return (switch (round.phase()) {
            case LOBBY -> round.waiting() ? texts.text("bar.waiting") : texts.text("bar.lobby", round.readyCount(), round.presentCount(), time);
            case COUNTDOWN -> texts.text("bar.countdown");
            case PLAYING -> texts.text("bar.playing", time);
            case RESULT -> texts.text("bar.result", time);
        }).color(Effects.PAPER);
    }

    private void refresh() {
        List<View.Line> lines = new ArrayList<>();
        List<Round.Standing> table = round.standings();
        if (table.isEmpty()) {
            views.values().forEach(view -> lines.add(new View.Line(Component.text(view.player.getUsername(), Effects.PAPER), Component.empty())));
        } else {
            for (Round.Standing standing : table) {
                lines.add(new View.Line(Component.text(standing.place() + ". " + name(standing.player()), standing.place() == 1 ? Effects.GOLD : Effects.PAPER), Blossom.symbol(standing.score())));
            }
        }
        views.values().forEach(view -> view.board(lines));
    }

    private void tell(String key, Object... values) {
        views.values().forEach(view -> view.player.sendMessage(Effects.gray(view.texts.text(key, values))));
    }

    private static void sound(Player player, SoundEvent sound, float pitch) {
        player.playSound(Sound.sound(sound, Sound.Source.PLAYER, 0.7f, pitch), Sound.Emitter.self());
    }

    /** Players read why the connection ends instead of "connection lost". */
    synchronized void close() {
        clear();
        List.copyOf(views.values()).forEach(view -> view.player.kick(view.texts.text("stopping")));
    }

    boolean full() {
        return server.connection().getOnlinePlayerCount() >= config.maxPlayers();
    }
}
