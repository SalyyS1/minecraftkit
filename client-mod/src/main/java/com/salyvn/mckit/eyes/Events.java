package com.salyvn.mckit.eyes;

import com.google.gson.JsonObject;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.DeathScreen;
import net.minecraft.client.gui.screens.LevelLoadingScreen;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.client.resources.sounds.SoundInstance;
import net.minecraft.client.sounds.WeighedSoundEvents;
import net.minecraft.core.Holder;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.locale.Language;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.contents.TranslatableContents;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.effect.MobEffect;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.phys.Vec3;

/**
 * What happens to the player, as numbered lines: the things a person notices without asking. Most of them are found by comparing
 * every game tick with the one before, so they need no knowledge of packets. Everything but the reading runs on the game thread.
 */
public final class Events {
    private record Line(long number, long time, JsonObject data) {
    }

    private static final int KEEP = 1000;
    private static final Deque<Line> LINES = new ArrayDeque<>();
    private static long number;
    /** Lines after this number answer the last thing the assistant did. */
    private static long lastAction;
    private static volatile long lastActionTime;

    private Events() {
    }

    // ------------------------------------------------------------ the list
    private static JsonObject tell(String what, Object... more) {
        JsonObject data = Json.put(Json.of("n", 0, "what", what), more);
        synchronized (LINES) {
            data.addProperty("n", ++number);
            LINES.addLast(new Line(number, System.currentTimeMillis(), data));
            if (LINES.size() > KEEP) {
                LINES.removeFirst();
            }
            LINES.notifyAll();
        }
        return data;
    }

    static long now() {
        synchronized (LINES) {
            return number;
        }
    }

    static void action() {
        synchronized (LINES) {
            lastAction = number;
        }
        touched();
    }

    /** The player himself used mouse or keyboard just now. Called where it happens, on the game thread: on a slow computer the command came long before. */
    static void touched() {
        lastActionTime = System.currentTimeMillis();
    }

    /** Lines after a number, of all kinds or of some. `ago` is how many seconds each is old now. */
    static List<JsonObject> since(long from, Collection<String> kinds) {
        List<JsonObject> out = new ArrayList<>();
        long now = System.currentTimeMillis();
        synchronized (LINES) {
            if (from >= number) {
                return out;                                     // the common case, asked in every tick of a walk
            }
            for (Line line : LINES) {
                if (line.number > from && (kinds == null || kinds.isEmpty() || kinds.contains(line.data.get("what").getAsString()))) {
                    out.add(Json.put(line.data.deepCopy(), "ago", (now - line.time) / 100 / 10.0));
                }
            }
        }
        return out;
    }

    static boolean happened(String kind, String words) {
        long from;
        synchronized (LINES) {
            from = lastAction;
        }
        return since(from, Set.of(kind)).stream().anyMatch(event -> words == null || Texts.contains(Json.text(event, "text", ""), words));
    }

    /** Waits until there is a line after this number, at most so long. */
    private static void await(long from, long millis) throws InterruptedException {
        long end = System.currentTimeMillis() + millis;
        synchronized (LINES) {
            while (number <= from) {
                long left = end - System.currentTimeMillis();
                if (left <= 0) {
                    return;
                }
                LINES.wait(left);
            }
        }
    }

    /** The stream: one line per event as soon as it happens. After ten quiet seconds an empty one, so that both sides know the other is there. */
    static JsonObject watch(JsonObject args, Commands.News news) throws Exception {
        double seconds = Math.min(86_400, Json.number(args, "seconds", 10));
        List<String> kinds = Json.words(args, "kinds");
        List<String> until = Json.words(args, "until");
        for (String kind : until) {
            if (!kinds.isEmpty() && !kinds.contains(kind)) {
                kinds.add(kind);
            }
        }
        long at = args.has("since") ? (long) Json.number(args, "since", 0) : now();
        long end = System.currentTimeMillis() + (long) (seconds * 1000);
        long first;
        synchronized (LINES) {
            first = LINES.isEmpty() ? number + 1 : LINES.peekFirst().number;
            at = at > number ? 0 : at;                          // a number of an earlier client
        }
        long lost = Math.max(0, first - at - 1);
        int count = 0;
        long quiet = System.currentTimeMillis();
        while (true) {
            for (JsonObject event : since(at, null)) {
                at = event.get("n").getAsLong();
                String kind = event.get("what").getAsString();
                if (kinds.isEmpty() || kinds.contains(kind)) {
                    news.tell(event);
                    count++;
                    quiet = System.currentTimeMillis();
                    if (until.contains(kind)) {
                        return Json.of("last", at, "events", count, "lost", lost == 0 ? null : lost, "ended_by", kind);
                    }
                }
            }
            long left = end - System.currentTimeMillis();
            if (left <= 0) {
                return Json.of("last", at, "events", count, "lost", lost == 0 ? null : lost);
            }
            if (System.currentTimeMillis() - quiet > 10_000) {
                news.tell(Json.of("what", "quiet", "n", at));
                quiet = System.currentTimeMillis();
            }
            await(at, Math.min(left, 2000));
        }
    }

    // ------------------------------------------------------------ what the last tick looked like
    private static LocalPlayer player;
    private static ClientLevel level;
    private static Vec3 place;
    private static int settling;                                // ticks until the first bag and health of a new life have arrived
    private static float health;
    private static float shield;                                // yellow hearts
    private static DamageSource damage;
    private static final Blow BLOW = new Blow();                // a hit whose health has not come yet
    private static boolean wounded;
    private static boolean hungry;
    private static boolean dead;
    private static int dying;
    private static long died;
    private static int reborn;
    private static double ground;
    private static boolean aloft;
    private static boolean falling;
    private static Screen screen;
    private static String screenTitle;
    private static Map<String, Integer> screenLines = Map.of();
    private static int[] stacks = new int[0];
    private static Map<String, Integer> bag = Map.of();
    private static Map<String, String> names = Map.of();
    private static Map<Holder<MobEffect>, Integer> effects = Map.of();
    private static int xpLevel;
    private static int xpPoints;
    private static final Map<UUID, String> BARS = new LinkedHashMap<>();
    private static List<String> sidebar = List.of();
    private static long ticks;
    private static final Map<String, Long> TOLD = new HashMap<>();

    /** Whoever only looks must not be able to break the game or its connection: what goes wrong here is written down and the game goes on. */
    private static void safely(String what, Runnable look) {
        try {
            look.run();
        } catch (RuntimeException | LinkageError error) {
            if (!often("trouble " + what + error.getClass().getName(), 1200)) {
                Eyes.LOG.error("MCKit Eyes could not read {}", what, error);
            }
        }
    }

    public static void beforeTick() {
        safely("the place of the player", Events::before);
    }

    public static void afterTick() {
        ticks++;
        safely("what happened to the player", Events::after);
    }

    static void said(String kind, Component message, String text) {
        safely("a message", () -> hear(kind, message, text));
    }

    public static void sound(SoundInstance sound, WeighedSoundEvents known) {
        safely("a sound", () -> listen(sound, known));
    }

    /** Between two ticks the game reads the messages of the server: whoever stands somewhere else now was put there. */
    private static void before() {
        LocalPlayer me = Minecraft.getInstance().player;
        if (me == null || me != player || place == null || me.isPassenger() || settling > 0 || me.isDeadOrDying()) {
            return;
        }
        double far = me.position().distanceTo(place);
        if (far >= 4) {
            jumped(me, far, null);
        } else if (far > 0.4 && !often("pulled", 60)) {
            tell("pulled", "blocks", far);
        }
        if (far > 0.4) {
            place = me.position();
            ground = me.getY();
        }
    }

    private static void jumped(LocalPlayer me, double far, String world) {
        if (!often("jump", 10)) {                               // a camera flight by teleport is one jump, not twenty in a second
            Screen open = Port.screen();
            tell("jump", "blocks", world == null ? far : null, "world", world, "x", me.getX(), "y", me.getY(), "z", me.getZ(), "window", open == null || passing(open) ? null : Texts.plain(open.getTitle()));
        }
    }

    private static void after() {
        Minecraft game = Minecraft.getInstance();
        LocalPlayer me = game.player;
        if (me == null || game.level == null) {
            if (player != null) {
                player = null;
                level = null;
                place = null;
                tell("left");
            }
            screens();
            return;
        }
        if (me != player) {
            newBody(game, me);
        }
        if (settling > 0 && --settling == 0) {
            health = me.getHealth();
            shield = me.getAbsorptionAmount();
            damage = me.getLastDamageSource();
            readBag(me, false);
            effects = effectsNow(me);
            xpLevel = me.experienceLevel;
            xpPoints = me.totalExperience;
            ground = me.getY();
        }
        if (reborn > 0 && --reborn == 0) {
            tell("respawn", "x", me.getX(), "y", me.getY(), "z", me.getZ(), "seconds", (System.currentTimeMillis() - died) / 1000.0, "ground", new Ground(game.level, false).foot(me.blockPosition(), 4) != null);
        }
        life(me);
        screens();
        if (settling == 0) {
            fall(me);
            readBag(me, true);
            magic(me);
            hud();
        }
        place = me.position();
    }

    private static void newBody(Minecraft game, LocalPlayer me) {
        if (player == null) {
            BARS.clear();
            sidebar = List.of();
            tell("joined", "world", game.level.dimension().identifier(), "x", me.getX(), "y", me.getY(), "z", me.getZ());
            dead = false;
        } else if (dead) {
            reborn = 6;                                         // the server sends the place a moment later
        } else if (level != game.level) {
            jumped(me, 0, game.level.dimension().identifier().toString());
        }
        dead = false;
        dying = 0;
        BLOW.forget();
        player = me;
        level = game.level;
        place = null;
        settling = 20;
        aloft = false;
        falling = false;
    }

    /** Tells something of one kind at most once in so many ticks. */
    private static boolean often(String key, int pause) {
        Long last = TOLD.get(key);
        if (last != null && ticks - last < pause) {
            return true;
        }
        if (TOLD.size() > 500) {
            TOLD.values().removeIf(told -> ticks - told > 1200);
        }
        TOLD.put(key, ticks);
        return false;
    }

    // ------------------------------------------------------------ health, death, falls
    private static void life(LocalPlayer me) {
        if (me.isDeadOrDying()) {
            if (!dead) {
                dead = true;
                died = System.currentTimeMillis();
                dying = 5;                                      // the reason comes with the screen
            }
            if (dying > 0 && (--dying == 0 || Port.screen() instanceof DeathScreen)) {
                dying = 0;
                DamageSource last = me.getLastDamageSource();
                Component reason = Port.screen() instanceof DeathScreen screen ? screen.causeOfDeath : null;
                tell("death", "text", Texts.plain(reason), "cause", cause(last), "by", attacker(me, last), "x", me.getX(), "y", me.getY(), "z", me.getZ());
            }
            return;
        }
        if (settling > 0) {
            return;
        }
        DamageSource last = me.getLastDamageSource();
        boolean hit = last != null && last != damage && me.hurtTime > 0;
        float lost = Math.max(0, health - me.getHealth());
        float worn = Math.max(0, shield - me.getAbsorptionAmount());        // yellow hearts also vanish by themselves
        long now = System.currentTimeMillis();
        if (hit) {
            BLOW.hit(now);
        }
        float taken = lost + (BLOW.open() ? worn : 0);
        if (taken > 0.05f || BLOW.tookNothing(now) && !often("struck", 20)) {
            tell("hurt", "hearts", Math.round(taken * 5) / 10.0, "health", me.getHealth(), "cause", cause(last), "by", attacker(me, last));
            wounded = true;
            BLOW.forget();
        } else if (wounded && me.getHealth() >= me.getMaxHealth()) {
            wounded = false;
            tell("healthy", "health", me.getHealth());
        }
        damage = last;
        health = me.getHealth();
        shield = me.getAbsorptionAmount();
        boolean empty = me.getFoodData().getFoodLevel() <= 6;
        if (empty && !hungry) {
            tell("hungry", "food", me.getFoodData().getFoodLevel());
        }
        hungry = empty;
    }

    private static String cause(DamageSource source) {
        return source == null ? null : source.typeHolder().unwrapKey().map(key -> key.identifier().getPath()).orElse(source.getMsgId());
    }

    private static JsonObject attacker(LocalPlayer me, DamageSource source) {
        Entity by = source == null ? null : source.getEntity() != null ? source.getEntity() : source.getDirectEntity();
        return by == null || by == me ? null : Sight.where(Json.of("type", BuiltInRegistries.ENTITY_TYPE.getKey(by.getType()).getPath(), "name", by.hasCustomName() || by instanceof net.minecraft.world.entity.player.Player
            ? Texts.plain(by.getDisplayName()) : null, "id", by.getId()), me, by.position());
    }

    private static void fall(LocalPlayer me) {
        boolean held = me.onGround() || me.isInWater() || me.onClimbable() || me.getAbilities().flying || me.isPassenger() || me.isFallFlying() || me.isSpectator();
        if (held) {
            if (aloft && ground - me.getY() > 3.5 && !me.getAbilities().flying) {
                tell("fell", "deep", Math.round(ground - me.getY()));
            }
            ground = me.getY();
            aloft = false;
            falling = false;
        } else {
            aloft = true;
            ground = Math.max(ground, me.getY());
            if (!falling && ground - me.getY() > 8 && new Ground(level, false).depth(me.blockPosition()) == null) {
                falling = true;
                tell("fell", "out_of_world", true, "y", me.getY());
            }
        }
    }

    // ------------------------------------------------------------ windows
    private static boolean passing(Screen screen) {
        return screen instanceof LevelLoadingScreen || screen.getClass().getSimpleName().contains("Progress") || Look.kind(screen).equals("connecting");
    }

    /** Kind and title of the open window. */
    static JsonObject window() {
        Screen open = Port.screen();
        return open == null ? null : Json.of("kind", Look.kind(open), "title", Texts.plain(open.getTitle()));
    }

    private static void screens() {
        Screen open = Port.screen();
        if (open != null && passing(open)) {
            open = null;
        }
        if (open != screen) {
            String title = open == null ? null : Texts.plain(open.getTitle());
            if (open == null) {
                tell("window_closed", "title", screenTitle, "by", System.currentTimeMillis() - lastActionTime < 700 ? "you" : "server");
            } else {
                String kind = Look.kind(open);
                tell("window_opened", "kind", kind, "title", title, "instead_of", screen == null ? null : screenTitle,
                    "text", kind.equals("disconnected") || kind.equals("question") ? String.join(" ", lines(open).keySet()) : null);
            }
            screen = open;
            screenTitle = title;
            screenLines = open == null ? Map.of() : lines(open);
            TOLD.put("filled", ticks);
        } else if (open != null && ticks % 4 == 0) {
            Map<String, Integer> now = lines(open);
            if (!now.equals(screenLines)) {
                // The things in a chest come a moment after the chest: that is no change, it is the window.
                if (screenLines.isEmpty() && ticks - TOLD.getOrDefault("filled", 0L) < 20) {
                    screenLines = now;
                    return;
                }
                List<String> changes = new ArrayList<>();
                screenLines.forEach((line, count) -> {
                    if (now.getOrDefault(line, 0) < count) {
                        changes.add("- " + line);
                    }
                });
                now.forEach((line, count) -> {
                    if (screenLines.getOrDefault(line, 0) < count) {
                        changes.add("+ " + line);
                    }
                });
                boolean clock = shapes(now).equals(shapes(screenLines));
                screenLines = now;
                if (clock && often("clock", 40)) {
                    return;                                     // only numbers run: every two seconds is enough
                }
                tell("window_changed", "kind", Look.kind(open), "title", screenTitle, "changes", changes.stream().limit(12).toList(), "more", changes.size() > 12 ? changes.size() - 12 : null);
            }
        }
    }

    private static Map<String, Integer> shapes(Map<String, Integer> lines) {
        Map<String, Integer> out = new HashMap<>();
        lines.forEach((line, count) -> out.merge(shape(line), count, Integer::sum));
        return out;
    }

    /** What stands in a window, as lines with how often each is there. What the player types himself does not count. */
    private static Map<String, Integer> lines(Screen open) {
        Map<String, Integer> out = new LinkedHashMap<>();
        Look.widgets(open, widget -> {
            if (widget.visible && widget.getMessage() != null) {
                String state = widget.active || widget instanceof net.minecraft.client.gui.components.AbstractStringWidget ? "" : " (switched off)";
                Texts.pieces(widget.getMessage()).forEach(piece -> out.merge(piece + state, 1, Integer::sum));
            }
        });
        if (open instanceof AbstractContainerScreen<?> container) {
            Texts.pieces(open.getTitle()).forEach(piece -> out.merge(piece, 1, Integer::sum));
            for (Slot slot : container.getMenu().slots) {
                if (slot.hasItem() && !(slot.container instanceof Inventory)) {
                    ItemStack stack = slot.getItem();
                    out.merge(Texts.plain(stack.getHoverName()) + (stack.getCount() > 1 ? " x" + stack.getCount() : ""), 1, Integer::sum);
                    var lore = stack.get(net.minecraft.core.component.DataComponents.LORE);
                    if (lore != null) {
                        lore.lines().forEach(line -> Texts.lines(line).forEach(words -> out.merge(words, 1, Integer::sum)));
                    }
                }
            }
        }
        return out;
    }

    // ------------------------------------------------------------ bag, effects, experience
    private static void readBag(LocalPlayer me, boolean compare) {
        Inventory own = me.getInventory();
        int size = own.getContainerSize();
        ItemStack hand = me.containerMenu.getCarried();
        int[] now = new int[size * 2 + 2];
        for (int i = 0; i <= size; i++) {
            ItemStack stack = i < size ? own.getItem(i) : hand;
            now[i * 2] = stack.isEmpty() ? 0 : System.identityHashCode(stack);
            now[i * 2 + 1] = stack.getCount();
        }
        if (compare && java.util.Arrays.equals(now, stacks)) {
            return;                                             // nothing was touched: 20 times a second this is all the work
        }
        stacks = now;
        Map<String, Integer> counted = new LinkedHashMap<>();
        Map<String, String> called = new HashMap<>();
        for (int i = 0; i <= size; i++) {
            ItemStack stack = i < size ? own.getItem(i) : hand;
            if (!stack.isEmpty()) {
                String name = Texts.plain(stack.getHoverName());
                String key = BuiltInRegistries.ITEM.getKey(stack.getItem()) + " " + name;
                counted.merge(key, stack.getCount(), Integer::sum);
                called.put(key, name);
            }
        }
        if (compare) {
            Set<String> all = new HashSet<>(bag.keySet());
            all.addAll(counted.keySet());
            for (String key : all) {
                int change = counted.getOrDefault(key, 0) - bag.getOrDefault(key, 0);
                if (change != 0) {
                    tell(change > 0 ? "got" : "lost", "item", called.getOrDefault(key, names.get(key)), "id", key.substring(0, key.indexOf(' ')).replace("minecraft:", ""), "count", Math.abs(change));
                }
            }
        }
        bag = counted;
        names = called;
    }

    private static Map<Holder<MobEffect>, Integer> effectsNow(LocalPlayer me) {
        Map<Holder<MobEffect>, Integer> now = new HashMap<>();
        me.getActiveEffects().forEach(effect -> now.put(effect.getEffect(), effect.getAmplifier()));
        return now;
    }

    private static void magic(LocalPlayer me) {
        for (MobEffectInstance effect : me.getActiveEffects()) {
            Integer before = effects.get(effect.getEffect());
            if (before == null || before != effect.getAmplifier()) {
                tell("effect", "name", effect.getEffect().value().getDisplayName().getString(), "level", effect.getAmplifier() + 1, "seconds", effect.isInfiniteDuration() ? null : effect.getDuration() / 20,
                    "hidden", effect.showIcon() ? null : true);
            }
        }
        for (Holder<MobEffect> gone : effects.keySet()) {
            if (!me.hasEffect(gone)) {
                tell("effect_gone", "name", gone.value().getDisplayName().getString());
            }
        }
        if (!effects.isEmpty() || !me.getActiveEffects().isEmpty()) {
            effects = effectsNow(me);
        }
        if ((me.experienceLevel != xpLevel || me.totalExperience != xpPoints) && !often("xp", 10)) {
            tell("xp", "level", me.experienceLevel, "change", me.experienceLevel - xpLevel, "points", me.totalExperience - xpPoints);
            xpLevel = me.experienceLevel;
            xpPoints = me.totalExperience;
        }
    }

    // ------------------------------------------------------------ boss bars and the list at the side
    /** A text without its numbers: a counter that runs is no news every second. */
    private static String shape(String text) {
        return text.replaceAll("\\d+([.,:]\\d+)*", "#");
    }

    private static void hud() {
        if (ticks % 5 != 0) {
            return;
        }
        Map<UUID, String> now = new LinkedHashMap<>();
        Port.bossBars().events.forEach((id, bar) -> now.put(id, Texts.plain(bar.getName())));
        now.forEach((id, text) -> {
            String before = BARS.get(id);
            if (!text.isEmpty() && (before == null || !shape(before).equals(shape(text))) && !often("bar " + shape(text), 100)) {
                tell("bossbar", "text", text);
            }
        });
        BARS.forEach((id, text) -> {
            if (!now.containsKey(id) && !text.isEmpty() && !often("bar gone " + shape(text), 100)) {
                tell("bossbar", "text", text, "gone", true);
            }
        });
        BARS.clear();
        BARS.putAll(now);
        List<String> side = Look.sidebarLines();
        if (!side.equals(sidebar)) {
            List<String> fresh = side.stream().filter(line -> !line.isEmpty() && !sidebar.contains(line) && !often("side " + shape(line), 60)).toList();
            if (!fresh.isEmpty()) {
                tell("sidebar", "lines", fresh);
            }
            sidebar = side;
        }
    }

    // ------------------------------------------------------------ words of the server
    /** From the journal: chat, title, subtitle, actionbar. */
    private static void hear(String kind, Component message, String text) {
        if (kind.equals("actionbar") && often("actionbar " + shape(text), 100)) {
            return;
        }
        if (!kind.equals("chat")) {
            if (!often(kind + " " + text, 40)) {
                tell(kind, "text", text);
            }
            return;
        }
        String from = speaker(message, text);
        String mine = player == null ? null : player.getGameProfile().name();
        boolean own = from != null && from.equals(mine);
        boolean whisper = message.getContents() instanceof TranslatableContents words && words.getKey().equals("commands.message.display.incoming");
        tell("chat", "text", text, "from", from, "mine", own ? true : null, "to_me", !own && (from != null || whisper || mine != null && Texts.contains(text, mine)) ? true : null);
    }

    /** The player who wrote a line: the game says it in its own lines, chat plugins put his name before a sign. */
    private static String speaker(Component message, String text) {
        if (message.getContents() instanceof TranslatableContents words) {
            int at = switch (words.getKey()) {
                case "chat.type.text", "chat.type.announcement", "chat.type.emote", "commands.message.display.incoming" -> 0;
                case "chat.type.team.text", "chat.type.team.sent" -> 1;
                default -> -1;
            };
            if (at >= 0 && words.getArgs().length > at) {
                return words.getArgs()[at] instanceof Component name ? Texts.plain(name) : String.valueOf(words.getArgs()[at]);
            }
        }
        var connection = Minecraft.getInstance().getConnection();
        if (connection != null) {
            for (var info : connection.getOnlinePlayers()) {
                String name = info.getProfile().name();
                int at = text.indexOf(name);
                if (at >= 0 && at < 40 && text.substring(at + name.length()).matches("[\\s\\])>]{0,3}[:>»›|~-].*")) {
                    return name;
                }
            }
        }
        return null;
    }

    // ------------------------------------------------------------ sounds
    /** Every sound the game is asked to play, also when its file is missing. Its caption is the one deaf players read. */
    private static void listen(SoundInstance sound, WeighedSoundEvents known) {
        Minecraft game = Minecraft.getInstance();
        LocalPlayer me = game.player;
        if (me == null || game.level == null || !game.isSameThread()) {
            return;
        }
        String id = sound.getIdentifier().toString().replace("minecraft:", "");
        Component subtitle = known == null ? null : known.getSubtitle();
        String text = Texts.plain(subtitle);
        if (text == null || text.isEmpty()) {
            String key = "subtitles." + id;                     // without the list of sounds most captions still have the name of their sound
            text = known == null && Language.getInstance().has(key) ? Language.getInstance().getOrDefault(key) : null;
        }
        boolean everywhere = sound.isRelative() || sound.getAttenuation() == SoundInstance.Attenuation.NONE;
        Vec3 at = new Vec3(sound.getX(), sound.getY(), sound.getZ());
        double far = everywhere ? 0 : at.distanceTo(me.position());
        double reach = Math.max(1, sound.getVolume()) * 16;
        if (text == null && !id.contains(":") || !everywhere && far > reach) {
            return;                                             // clicks of buttons, music, and what is too far to hear
        }
        if (far < 1.5 && !everywhere && sound.getSource() == net.minecraft.sounds.SoundSource.PLAYERS && id.endsWith(".step")) {
            return;                                             // his own feet
        }
        JsonObject spot = everywhere ? new JsonObject() : Sight.where(new JsonObject(), me, at);
        if (often("sound " + (text == null ? id : text) + spot.get("side"), 60)) {
            return;                                             // captions of the game stay three seconds, too
        }
        tell("sound", "text", text, "id", id, "unknown", known == null && id.contains(":") ? true : null, "side", spot.get("side"), "angle", spot.get("angle"), "steps", spot.get("steps"));
    }

    // ------------------------------------------------------------ in words
    /** One event as a short sentence, for answers of other commands. */
    static String sentence(JsonObject event) {
        String text = Json.text(event, "text", "");
        return switch (Json.text(event, "what", "")) {
            case "hurt" -> "the player was hurt" + (event.has("cause") ? " (" + Json.text(event, "cause", "").replace('_', ' ') + ")" : "");
            case "fell" -> event.has("deep") ? "the player fell " + event.get("deep") + " blocks" : "the player fell out of the world";
            case "title" -> "big letters appeared: \"" + text + "\"";
            case "chat" -> "somebody spoke: \"" + text + "\"";
            case "jump" -> "the server moved the player";
            case "death" -> "the player died";
            default -> "something happened";
        };
    }
}
