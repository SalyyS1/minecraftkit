package com.salyvn.mckit.eyes;

import com.google.gson.JsonObject;
import com.mojang.blaze3d.systems.RenderSystem;
import java.io.IOException;
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.screens.ConnectScreen;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.client.multiplayer.ServerData;
import net.minecraft.client.multiplayer.resolver.ServerAddress;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.component.DataComponents;
import net.minecraft.network.chat.Component;
import net.minecraft.server.packs.repository.Pack;
import net.minecraft.server.packs.repository.PackRepository;
import net.minecraft.world.inventory.Slot;

/** The list of commands. Every one gets a JSON object and gives one back; {@link Eyes.Refused} carries a reason in words. */
final class Commands {
    static final String VERSION = "1.0.0";

    interface News {
        void tell(String event) throws IOException;
    }

    private Commands() {
    }

    static JsonObject run(String command, JsonObject args, News news) throws Exception {
        return switch (command) {
            case "hello" -> Eyes.call(Commands::hello);
            case "state" -> Eyes.call(() -> Look.state(args));
            case "screen" -> Eyes.call(() -> Look.screen(Json.flag(args, "all", false)));
            case "texts" -> Texts.json(Texts.onScreen());
            case "entities" -> Eyes.call(() -> entities(args));
            case "connect" -> connect(args);
            case "disconnect" -> Eyes.call(Commands::disconnect);
            case "look_at" -> Hands.lookAt(args);
            case "walk_to" -> Walk.run(args);
            case "use" -> Hands.worldClick(args, false);
            case "attack" -> Hands.worldClick(args, true);
            case "select" -> Hands.select(args);
            case "click" -> Hands.click(args);
            case "hover" -> Hands.hover(args);
            case "scroll" -> Hands.scroll(args);
            case "type" -> Hands.type(args);
            case "key" -> Hands.key(args);
            case "close" -> Hands.close();
            case "command", "chat" -> say(command, Json.text(args, "text", "").strip());
            case "wait_for" -> waitFor(args);
            case "shot" -> Lens.shot(args);
            case "film" -> Lens.film(args, news);
            case "sheet" -> Lens.sheet(args);
            case "perf" -> perf(args);
            case "log" -> Journal.troubles((long) Json.number(args, "since", Json.flag(args, "all", false) ? 0 : -1));
            case "mark" -> Json.of("number", Journal.now());
            case "packs" -> packs(args);
            case "reload_packs" -> reload();
            case "quit" -> quit();
            default -> throw new Eyes.Refused("unknown command \"" + command + "\"");
        };
    }

    private static JsonObject hello() {
        Minecraft game = Look.game();
        Runtime memory = Runtime.getRuntime();
        return Json.of("mod", VERSION, "game", net.minecraft.SharedConstants.getCurrentVersion().name(), "pid", ProcessHandle.current().pid(), "name", game.getUser().getName(),
            "account", offline() ? "offline" : "own account", "in_world", game.level != null, "server", game.getCurrentServer() == null ? null : game.getCurrentServer().ip,
            "window", game.getWindow().getWidth() + "x" + game.getWindow().getHeight(), "renderer", RenderSystem.getDevice().getRenderer(),
            "loading", game.getOverlay() != null || !game.isGameLoadFinished(), "heap_mb", (memory.totalMemory() - memory.freeMemory()) >> 20, "heap_limit_mb", memory.maxMemory() >> 20);
    }

    // ------------------------------------------------------------ servers
    private static boolean offline() {
        return Look.game().getUser().getAccessToken().length() < 20;
    }

    private static JsonObject connect(JsonObject args) throws Exception {
        String address = Json.text(args, "server", "").strip();
        if (!ServerAddress.isValidAddress(address)) {
            throw new Eyes.Refused("\"" + address + "\" is no server address; write host or host:port");
        }
        ServerAddress server = ServerAddress.parseString(address);
        if (offline() && !local(server.getHost())) {
            throw new Eyes.Refused("this client runs without an account, so it only joins servers on this computer or in the local network. "
                + "For " + address + " start your own launcher with your account and the MCKit Eyes mod, see the guide");
        }
        String packs = Json.text(args, "packs", "accept");
        double seconds = Math.min(600, Json.number(args, "timeout", 90));
        long end = System.currentTimeMillis() + (long) (seconds * 1000);
        while (Eyes.call(() -> Look.game().getOverlay() != null || !Look.game().isGameLoadFinished())) {
            if (System.currentTimeMillis() > end) {
                throw new Eyes.Refused("the game was still loading after " + (int) seconds + " s");
            }
            Thread.sleep(200);
        }
        Journal.action();
        Eyes.call(() -> {
            ServerData data = new ServerData("MCKit Eyes", address, ServerData.Type.OTHER);
            data.setResourcePackStatus(switch (packs) {
                case "decline" -> ServerData.ServerPackStatus.DISABLED;
                case "ask" -> ServerData.ServerPackStatus.PROMPT;
                default -> ServerData.ServerPackStatus.ENABLED;
            });
            if (Look.game().level != null) {
                Look.game().disconnectFromWorld(Component.empty());
            }
            ConnectScreen.startConnecting(new TitleScreen(), Look.game(), server, data, false, null);
            return null;
        });
        long start = System.currentTimeMillis();
        while (true) {
            Thread.sleep(100);
            Boolean there = Eyes.call(() -> {
                Screen screen = Look.game().screen;
                if (screen instanceof net.minecraft.client.gui.screens.DisconnectedScreen) {
                    throw new Eyes.Refused("the server refused or closed the connection. " + Look.where());
                }
                if (packs.equals("ask") && screen instanceof net.minecraft.client.gui.screens.ConfirmScreen) {
                    return true;
                }
                LocalPlayer me = Look.game().player;
                return Look.game().level != null && me != null && !Look.packsBusy() && here() && !(screen instanceof net.minecraft.client.gui.screens.LevelLoadingScreen);
            });
            if (there) {
                break;
            }
            if (System.currentTimeMillis() > end) {
                throw new Eyes.Refused("not in the world after " + (int) seconds + " s. " + Eyes.call(Look::where));
            }
        }
        return Eyes.call(() -> Json.of("server", address, "seconds", (System.currentTimeMillis() - start) / 1000.0, "screen", Look.screenName(), "packs", Journal.packs(),
            "player", Look.game().player == null ? null : Look.game().player.getGameProfile().name()));
    }

    /** The chunk of the player has arrived. Asked by column: a player who falls out of the world is in no loaded block. */
    private static boolean here() {
        var at = Look.game().player.chunkPosition();
        return Look.game().level.getChunkSource().hasChunk(at.x, at.z);
    }

    private static boolean local(String host) {
        try {
            InetAddress[] all = InetAddress.getAllByName(host);
            return Arrays.stream(all).allMatch(one -> one.isLoopbackAddress() || one.isSiteLocalAddress() || one.isLinkLocalAddress() || (one.getAddress().length == 16 && (one.getAddress()[0] & 0xFE) == 0xFC));
        } catch (UnknownHostException unknown) {
            return false;
        }
    }

    private static JsonObject disconnect() {
        boolean was = Look.game().level != null;
        if (was) {
            Look.game().disconnectFromWorld(Component.empty());
            Look.game().setScreen(new TitleScreen());
        }
        return Json.of("was_connected", was);
    }

    private static JsonObject say(String command, String text) throws Exception {
        if (text.isEmpty()) {
            throw new Eyes.Refused("nothing to send");
        }
        Journal.action();
        Eyes.call(() -> {
            LocalPlayer me = Look.player();
            if (command.equals("command") || text.startsWith("/")) {
                me.connection.sendCommand(text.startsWith("/") ? text.substring(1) : text);
            } else {
                me.connection.sendChat(text);
            }
            return null;
        });
        Eyes.waitTicks(3);
        return Json.of("sent", text, "screen", Eyes.call(Look::screenName));
    }

    private static JsonObject entities(JsonObject args) throws Exception {
        var found = Look.near(Json.number(args, "radius", 32), Json.text(args, "match", null));
        int most = (int) Json.number(args, "limit", 40);
        return Json.of("count", found.size(), "entities", found.stream().limit(most).map(Look::entity).toList());
    }

    // ------------------------------------------------------------ waiting
    private static JsonObject waitFor(JsonObject args) throws Exception {
        double seconds = Math.min(600, Json.number(args, "timeout", 10));
        long start = System.currentTimeMillis();
        long ticks = Eyes.tick() + (long) Json.number(args, "ticks", 0);
        List<String> known = List.of("ticks", "screen", "no_screen", "text", "gone", "chat", "title", "actionbar", "item", "entity", "near", "world", "packs");
        if (known.stream().noneMatch(args::has)) {
            throw new Eyes.Refused("wait for what? One or more of " + known);
        }
        while (true) {
            if (args.has("world")) {
                Eyes.waitPictures(2);                           // chunks get their shapes only while pictures are drawn
            }
            String missing = args.has("gone") ? "" : Eyes.call(() -> missing(args, List.of(), ticks));
            if (missing != null && (args.has("text") || args.has("gone"))) {
                List<Texts.Drawn> drawn = Texts.onScreen();
                missing = Eyes.call(() -> missing(args, drawn, ticks));
            }
            double passed = (System.currentTimeMillis() - start) / 1000.0;
            if (missing == null) {
                return Json.of("seconds", passed, "screen", Eyes.call(Look::screenName));
            }
            if (passed > seconds) {
                throw new Eyes.Refused("waited " + (seconds == Math.rint(seconds) ? String.valueOf((long) seconds) : String.valueOf(seconds)) + " s for " + missing + ". " + Eyes.call(Look::where));
            }
            Eyes.waitTicks(1);
        }
    }

    /** What is not yet true, in words; null when everything is. */
    private static String missing(JsonObject args, List<Texts.Drawn> drawn, long ticks) throws Exception {
        Minecraft game = Look.game();
        Screen screen = game.screen;
        if (args.has("ticks") && Eyes.tick() < ticks) {
            return "the ticks to pass";
        }
        if (Json.flag(args, "world", false) && (game.player == null || game.level == null || !here() || !game.levelRenderer.hasRenderedAllSections())) {
            return "the world to be drawn";
        }
        if (Json.flag(args, "packs", false) && Look.packsBusy()) {
            return "the resource packs to load";
        }
        if (Json.flag(args, "no_screen", false) && screen != null) {
            return "the screen to close";
        }
        String words = Json.text(args, "screen", null);
        if (words != null && (screen == null || !Texts.contains(screen.getTitle().getString(), words) && !Look.kind(screen).equals(words.toLowerCase(Locale.ROOT)))) {
            return "the screen \"" + words + "\"";
        }
        words = Json.text(args, "item", null);
        if (words != null && !hasItem(screen, words)) {
            return "the item \"" + words + "\"";
        }
        words = Json.text(args, "entity", null);
        if (words != null && Look.near(64, words).isEmpty()) {
            return "the entity \"" + words + "\"";
        }
        for (String kind : new String[] {"chat", "title", "actionbar"}) {
            String wanted = Json.text(args, kind, null);
            if (wanted != null && !Journal.heard(said -> (said.kind().equals(kind) || kind.equals("title") && said.kind().equals("subtitle")) && Texts.contains(said.text(), wanted))) {
                return "the " + kind + " \"" + wanted + "\"";
            }
        }
        double[] at = Json.numbers(args, "near", 3);
        if (at != null && Math.sqrt(Look.player().distanceToSqr(at[0], at[1], at[2])) > (at.length > 3 ? at[3] : 2)) {
            return "the player to be near " + at[0] + " " + at[1] + " " + at[2];
        }
        words = Json.text(args, "text", null);
        if (words != null && !visible(words, drawn, screen)) {
            return "the text \"" + words + "\"";
        }
        words = Json.text(args, "gone", null);
        if (words != null && visible(words, drawn, screen)) {
            return "the text \"" + words + "\" to go away";
        }
        return null;
    }

    private static boolean hasItem(Screen screen, String words) {
        var menu = screen instanceof AbstractContainerScreen<?> container ? container.getMenu() : Look.game().player == null ? null : Look.game().player.inventoryMenu;
        if (menu != null) {
            for (Slot slot : menu.slots) {
                if (slot.hasItem() && Texts.contains(slot.getItem().getHoverName().getString(), words)) {
                    return true;
                }
            }
        }
        return false;
    }

    /** Anywhere on the picture, or in a part that does not write its words itself: item names, lore, scrolled controls. */
    private static boolean visible(String words, List<Texts.Drawn> drawn, Screen screen) {
        if (drawn.stream().anyMatch(line -> Texts.contains(line.text(), words)) || Texts.contains(String.join(" ", drawn.stream().map(Texts.Drawn::text).toList()), words)) {
            return true;
        }
        if (screen == null) {
            return false;
        }
        boolean[] found = {Texts.contains(screen.getTitle().getString(), words)};
        Look.widgets(screen, (AbstractWidget widget) -> found[0] |= widget.visible && widget.getMessage() != null && Texts.contains(widget.getMessage().getString(), words));
        if (screen instanceof AbstractContainerScreen<?> container) {
            for (Slot slot : container.getMenu().slots) {
                var lore = slot.getItem().get(DataComponents.LORE);
                found[0] |= slot.hasItem() && Texts.contains(slot.getItem().getHoverName().getString(), words)
                    || lore != null && Texts.contains(String.join(" ", lore.lines().stream().map(Component::getString).toList()), words);
            }
        }
        return found[0];
    }

    // ------------------------------------------------------------ measuring
    private static JsonObject perf(JsonObject args) throws Exception {
        double seconds = Math.max(0.5, Math.min(60, Json.number(args, "seconds", 3)));
        List<Double> frames = new ArrayList<>();
        Eyes.HURRY.incrementAndGet();
        try {
            Eyes.waitFrames(3);
            long end = System.nanoTime() + (long) (seconds * 1e9);
            long last = System.nanoTime();
            while (last < end) {
                Eyes.waitFrames(1);
                long now = System.nanoTime();
                frames.add((now - last) / 1e6);
                last = now;
            }
        } finally {
            Eyes.HURRY.decrementAndGet();
        }
        double sum = frames.stream().mapToDouble(Double::doubleValue).sum();
        frames.sort(null);
        return Eyes.call(() -> {
            Minecraft game = Look.game();
            Runtime memory = Runtime.getRuntime();
            JsonObject out = Json.of("fps", frames.size() * 1000 / sum, "frame_ms", sum / frames.size(), "slowest_5_percent_ms", frames.get((int) (frames.size() * 0.95)),
                "slowest_ms", frames.getLast(), "frames", frames.size(), "renderer", RenderSystem.getDevice().getRenderer(), "window", game.getWindow().getWidth() + "x" + game.getWindow().getHeight(),
                "heap_mb", (memory.totalMemory() - memory.freeMemory()) >> 20);
            if (game.level != null) {
                Json.put(out, "entities", game.level.getEntityCount(), "chunks", game.level.getChunkSource().getLoadedChunksCount(), "drawn_sections", game.levelRenderer.countRenderedSections(),
                    "particles", game.particleEngine.countParticles(), "ping_ms", game.player.connection.getPlayerInfo(game.player.getUUID()) == null ? null : game.player.connection.getPlayerInfo(game.player.getUUID()).getLatency());
            }
            return out;
        });
    }

    // ------------------------------------------------------------ resource packs
    private static JsonObject packs(JsonObject args) throws Exception {
        if (args.has("use")) {
            List<String> wanted = new ArrayList<>();
            args.getAsJsonArray("use").forEach(name -> wanted.add(name.getAsString()));
            Eyes.call(() -> {
                PackRepository packs = Look.game().getResourcePackRepository();
                packs.reload();
                List<String> ids = new ArrayList<>(packs.getSelectedIds());
                ids.removeIf(id -> id.startsWith("file/"));
                for (String name : wanted) {
                    String id = name.startsWith("file/") ? name : "file/" + name;
                    if (!packs.isAvailable(id)) {
                        throw new Eyes.Refused("no usable pack \"" + name + "\" in " + Look.game().getResourcePackDirectory() + ". There are: " + packs.getAvailableIds());
                    }
                    ids.add(id);
                }
                packs.setSelected(ids);
                Look.game().options.resourcePacks.clear();
                packs.getSelectedPacks().stream().filter(pack -> !pack.isFixedPosition()).map(Pack::getId).forEach(Look.game().options.resourcePacks::add);
                return null;
            });
            JsonObject loaded = reload();
            loaded.entrySet().removeIf(entry -> entry.getKey().equals("packs"));
            return Json.put(loaded, "packs", Eyes.call(Commands::packList));
        }
        return Eyes.call(() -> Json.of("packs", packList(), "server_packs", Journal.packs()));
    }

    private static List<JsonObject> packList() {
        return Look.game().getResourcePackRepository().getSelectedPacks().stream().map(pack -> Json.of("id", pack.getId(), "name", Texts.plain(pack.getTitle()), "about", Texts.plain(pack.getDescription()))).toList();
    }

    private static JsonObject reload() throws Exception {
        long mark = Journal.now();
        long start = System.nanoTime();
        List<String> before = Eyes.call(() -> List.copyOf(Look.game().getResourcePackRepository().getSelectedIds()));
        CompletableFuture<Void> done = Eyes.call(() -> Look.game().reloadResourcePacks());
        // When a pack cannot be loaded the game starts again without any pack and forgets this promise, so the red picture decides too.
        for (int quiet = 0; quiet < 10; ) {
            Thread.sleep(50);
            quiet = Eyes.call(() -> Look.game().getOverlay() != null) ? 0 : done.isDone() ? 10 : quiet + 1;
            if (System.nanoTime() - start > 300e9) {
                throw new Eyes.Refused("the packs were not loaded after 300 s");
            }
        }
        List<String> lost = new ArrayList<>(before);
        lost.removeAll(Eyes.call(() -> List.copyOf(Look.game().getResourcePackRepository().getSelectedIds())));
        return Json.put(Journal.troubles(mark), "seconds", (System.nanoTime() - start) / 1e9, "packs", Eyes.call(Commands::packList), "thrown_out", lost.isEmpty() ? null : lost);
    }

    private static JsonObject quit() throws Exception {
        CompletableFuture.delayedExecutor(300, java.util.concurrent.TimeUnit.MILLISECONDS).execute(() -> Look.game().execute(() -> {
            if (Look.game().level != null) {
                Look.game().disconnectFromWorld(Component.empty());
            }
            Look.game().stop();
        }));
        return Json.of("closing", true);
    }
}
