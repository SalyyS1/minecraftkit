package com.salyvn.mckit.eyes;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.mojang.blaze3d.platform.NativeImage;
import com.mojang.brigadier.tree.CommandNode;
import com.mojang.blaze3d.platform.Window;
import java.awt.Color;
import java.awt.Font;
import java.awt.Graphics2D;
import java.awt.RenderingHints;
import java.awt.image.BufferedImage;
import java.awt.image.DataBufferInt;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import javax.imageio.IIOImage;
import javax.imageio.ImageIO;
import javax.imageio.ImageWriteParam;
import javax.imageio.ImageWriter;
import javax.imageio.stream.ImageOutputStream;
import net.minecraft.client.CameraType;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Options;
import net.minecraft.util.Mth;

/** Pictures and films. The picture comes from the memory of the game, so no window has to be visible or in front. */
public final class Lens {
    public record Pose(double x, double y, double z, float yaw, float pitch) {
        static Pose between(Pose a, Pose b, double t) {
            return new Pose(Mth.lerp(t, a.x, b.x), Mth.lerp(t, a.y, b.y), Mth.lerp(t, a.z, b.z), (float) (a.yaw + Mth.wrapDegrees(b.yaw - a.yaw) * t), (float) Mth.lerp(t, a.pitch, b.pitch));
        }
    }

    public static volatile Pose freeCamera;
    public static volatile float fov;
    /** No HUD also means no toasts and no line around the block under the crosshair. */
    public static volatile boolean noHud;
    public static volatile boolean noScreen;
    /** Until then the answers to our own /tick commands are kept out of the chat, or every film would show them. */
    private static volatile long tickAnswersUntil;

    private static volatile Film film;
    /** The game clock after a film differs from the real one by this much; it must never jump back. */
    private static long clockShift;
    private static final Object ONE_AT_A_TIME = new Object();

    private Lens() {
    }

    // ------------------------------------------------------------ the view of one shot or film
    /** Everything that is changed for a picture and put back afterwards. */
    private static final class View implements AutoCloseable {
        private final Options options = Look.game().options;
        private final boolean hud = !Port.hudHidden();
        private final int guiScale = options.guiScale().get();
        private final CameraType camera = options.getCameraType();
        private final int width = Look.game().getWindow().getWidth();
        private final int height = Look.game().getWindow().getHeight();
        private boolean resized;

        static View open(JsonObject args) throws Exception {
            double[] size = args.has("size") ? Json.numbers(Json.of("size", Json.text(args, "size", "").replace('x', ' ')), "size", 2) : null;
            double[] from = Json.numbers(args, "camera", 5);
            if (size != null && (size[0] < 64 || size[1] < 64 || size[0] > 7680 || size[1] > 4320)) {
                throw new Eyes.Refused("size must be between 64x64 and 7680x4320");
            }
            return Eyes.call(() -> {
                View view = new View();
                boolean world = Look.game().level != null;
                if (from != null) {
                    Look.player();
                    freeCamera = new Pose(from[0], from[1], from[2], (float) from[3], (float) from[4]);
                }
                String person = Json.text(args, "person", from != null || args.has("path") ? "third" : null);
                if (person != null) {                           // third person also hides the hand and the crosshair
                    view.options.setCameraType(switch (person) {
                        case "third", "back" -> CameraType.THIRD_PERSON_BACK;
                        case "front", "face" -> CameraType.THIRD_PERSON_FRONT;
                        default -> CameraType.FIRST_PERSON;
                    });
                }
                boolean show = Json.flag(args, "hud", from == null && !args.has("path"));
                Port.hideHud(!show);
                noHud = !show;
                noScreen = !Json.flag(args, "screen", from == null && !args.has("path"));
                fov = world ? (float) Math.clamp(Json.number(args, "fov", 0), 0, 170) : 0;
                int scale = (int) Json.number(args, "gui_scale", -1);
                if (size != null || scale >= 0) {
                    view.resized = true;
                    if (scale >= 0) {
                        view.options.guiScale().set(scale);
                    }
                    resize(size == null ? view.width : (int) size[0], size == null ? view.height : (int) size[1]);
                }
                return view;
            });
        }

        private static void resize(int width, int height) {
            Window window = Look.game().getWindow();
            window.setWidth(width);
            window.setHeight(height);
            Port.resized();
        }

        @Override
        public void close() throws Exception {
            Eyes.call(() -> {
                freeCamera = null;
                fov = 0;
                noHud = false;
                noScreen = false;
                Port.hideHud(!hud);
                options.setCameraType(camera);
                if (resized) {
                    options.guiScale().set(guiScale);
                    resize(width, height);
                }
                return null;
            });
        }
    }

    /** Waits until the world around the camera has its shapes. Returns false when it still was not finished. */
    private static boolean settle(double seconds) throws Exception {
        long end = System.currentTimeMillis() + (long) (seconds * 1000);
        for (int quiet = 0; quiet < 3; ) {
            Eyes.waitFrames(1);
            boolean ready = Eyes.call(() -> Look.game().level == null || Port.worldDrawn() && !Port.loading());
            quiet = ready ? quiet + 1 : 0;
            if (System.currentTimeMillis() > end) {
                return false;
            }
        }
        return true;
    }

    // ------------------------------------------------------------ one picture
    static JsonObject shot(JsonObject args) throws Exception {
        Path file = target(args);
        synchronized (ONE_AT_A_TIME) {
            Eyes.HURRY.incrementAndGet();
            try (View view = View.open(args)) {
                boolean ready = settle(Json.number(args, "settle", args.has("camera") ? 8 : 4));
                Eyes.waitFrames(1);
                Around.View[] from = {null};
                CompletableFuture<BufferedImage> picture = Eyes.call(() -> {
                    from[0] = Around.view();
                    return capture();
                });
                BufferedImage whole = Eyes.result(picture, Eyes.PATIENCE);
                BufferedImage image = dress(whole, args);
                double[] cut = cut(whole, args);
                Eyes.call(() -> {
                    Around.remember(from[0], file, cut, image.getWidth(), image.getHeight());
                    return null;
                });
                long bytes = write(image, file, (float) Json.number(args, "quality", 0.85));
                return Json.of("file", file, "width", image.getWidth(), "height", image.getHeight(), "bytes", bytes,
                    "gui_scale", Eyes.call(() -> Look.game().getWindow().getGuiScale()), "unfinished", ready ? null : "some chunks were still being built");
            } finally {
                Eyes.HURRY.decrementAndGet();
            }
        }
    }

    private static Path target(JsonObject args) throws Eyes.Refused {
        Path file = Path.of(Json.text(args, "file", ""));
        String name = file.toString().toLowerCase(Locale.ROOT);
        if (!file.isAbsolute() || !(name.endsWith(".png") || name.endsWith(".jpg") || name.endsWith(".jpeg"))) {
            throw new Eyes.Refused("file must be a full path that ends in .jpg or .png");
        }
        return file;
    }

    private static CompletableFuture<BufferedImage> capture() {
        CompletableFuture<BufferedImage> answer = new CompletableFuture<>();
        Port.capture(raw -> {
            try (NativeImage image = raw) {
                BufferedImage copy = new BufferedImage(image.getWidth(), image.getHeight(), BufferedImage.TYPE_INT_RGB);
                int[] from = image.getPixels();
                System.arraycopy(from, 0, ((DataBufferInt) copy.getRaster().getDataBuffer()).getData(), 0, from.length);
                answer.complete(copy);
            } catch (RuntimeException error) {
                answer.completeExceptionally(error);
            }
        });
        return answer;
    }

    /** Cuts a part out and changes its size: `crop` in pixels of the picture, `zoom` keeps pixel art sharp. */
    private static BufferedImage dress(BufferedImage image, JsonObject args) throws Eyes.Refused {
        double[] crop = cut(image, args);
        if (crop != null) {
            image = image.getSubimage((int) crop[0], (int) crop[1], (int) crop[2], (int) crop[3]);
        }
        double zoom = Math.clamp(Json.number(args, "zoom", 1), 0.05, 16);
        if (zoom != 1) {
            image = scaled(image, Math.max(1, (int) Math.round(image.getWidth() * zoom)), Math.max(1, (int) Math.round(image.getHeight() * zoom)));
        }
        return image;
    }

    /** The part that was asked for, kept inside the picture: x, y, width, height; null for all of it. */
    private static double[] cut(BufferedImage image, JsonObject args) throws Eyes.Refused {
        double[] crop = Json.numbers(args, "crop", 4);
        if (crop == null) {
            return null;
        }
        int x = Math.clamp((int) crop[0], 0, image.getWidth() - 1);
        int y = Math.clamp((int) crop[1], 0, image.getHeight() - 1);
        return new double[] {x, y, Math.clamp((int) crop[2], 1, image.getWidth() - x), Math.clamp((int) crop[3], 1, image.getHeight() - y)};
    }

    private static BufferedImage scaled(BufferedImage image, int width, int height) {
        boolean smaller = width < image.getWidth();
        while (smaller && image.getWidth() > width * 2) {       // one big step would skip pixels
            image = draw(image, image.getWidth() / 2, Math.max(1, image.getHeight() / 2), true);
        }
        return draw(image, width, height, smaller);
    }

    private static BufferedImage draw(BufferedImage image, int width, int height, boolean smooth) {
        BufferedImage out = new BufferedImage(width, height, BufferedImage.TYPE_INT_RGB);
        Graphics2D pen = out.createGraphics();
        pen.setRenderingHint(RenderingHints.KEY_INTERPOLATION, smooth ? RenderingHints.VALUE_INTERPOLATION_BILINEAR : RenderingHints.VALUE_INTERPOLATION_NEAREST_NEIGHBOR);
        pen.drawImage(image, 0, 0, width, height, null);
        pen.dispose();
        return out;
    }

    private static long write(BufferedImage image, Path file, float quality) throws IOException {
        if (file.getParent() != null) {
            Files.createDirectories(file.getParent());
        }
        boolean png = file.toString().toLowerCase(Locale.ROOT).endsWith(".png");
        ImageWriter writer = ImageIO.getImageWritersByFormatName(png ? "png" : "jpeg").next();
        try (OutputStream out = Files.newOutputStream(file); ImageOutputStream stream = ImageIO.createImageOutputStream(out)) {
            ImageWriteParam how = writer.getDefaultWriteParam();
            if (!png) {
                how.setCompressionMode(ImageWriteParam.MODE_EXPLICIT);
                how.setCompressionQuality(Math.clamp(quality, 0.1f, 1f));
            }
            writer.setOutput(stream);
            writer.write(null, new IIOImage(image, null, null), how);
        } finally {
            writer.dispose();
        }
        return Files.size(file);
    }

    // ------------------------------------------------------------ films
    /** Runs on the game thread: one step after every drawn picture. */
    private static final class Film {
        Path folder;
        int fps;
        int total;
        int number;
        List<Pose> path;
        double clock;                                           // the pretended time, in milliseconds
        double step;                                            // how much of it one picture takes
        long started;
        long lateBy;
        final CompletableFuture<Void> done = new CompletableFuture<>();
        final List<CompletableFuture<Void>> writes = new ArrayList<>();
        final Semaphore room = new Semaphore(6);
        final ExecutorService pens = Executors.newFixedThreadPool(2, work -> {
            Thread thread = new Thread(work, "mckit-eyes-film");
            thread.setDaemon(true);
            return thread;
        });

        void afterFrame() {
            if (number > 0 || started > 0) {
                Path file = folder.resolve("%05d.jpg".formatted(number));
                room.acquireUninterruptibly();
                CompletableFuture<Void> write = capture().thenAcceptAsync(image -> {
                    try {
                        Lens.write(image, file, 0.95f);
                    } catch (IOException error) {
                        throw new java.io.UncheckedIOException(error);
                    }
                }, pens).whenComplete((nothing, error) -> room.release());
                writes.add(write);
                number++;
            } else {
                started = System.nanoTime();
            }
            if (number >= total) {
                film = null;
                done.complete(null);
                return;
            }
            pose();
            // The server lives in real time: wait for it here, or note how far the pictures fell behind.
            long wait = started + (long) (number * step * 1_000_000) - System.nanoTime();
            lateBy = Math.max(lateBy, -wait / 1_000_000);
            if (wait > 0) {
                java.util.concurrent.locks.LockSupport.parkNanos(wait);
            }
        }

        void pose() {
            if (path != null) {
                double t = total < 2 ? 0 : number / (double) (total - 1);
                t = t * t * (3 - 2 * t) * (path.size() - 1);
                int leg = Math.min((int) t, path.size() - 2);
                freeCamera = Pose.between(path.get(leg), path.get(leg + 1), t - leg);
            }
        }
    }

    public static void afterFrame() {
        Film now = film;
        if (now != null) {
            try {
                now.afterFrame();
            } catch (RuntimeException error) {
                film = null;
                now.done.completeExceptionally(error);
            }
        }
    }

    public static long clock(long now) {
        Film rolling = film;
        if (rolling != null) {
            if (rolling.started > 0) {
                rolling.clock += rolling.step;
            } else if (rolling.clock == 0) {
                rolling.clock = now + clockShift;
            }
            clockShift = Math.round(rolling.clock) - now;
            return Math.round(rolling.clock);
        }
        return now + clockShift;
    }

    /** The time of the picture that {@link #clock} has just set, for games that ask twice for one picture. */
    public static long sameClock(long now) {
        Film rolling = film;
        return rolling != null && rolling.clock > 0 ? Math.round(rolling.clock) : now + clockShift;
    }

    /**
     * Every picture shows the game exactly 20/fps ticks after the one before. When this computer draws slower than that,
     * the server is asked to run its ticks slower for the time of the film (needs the right to use /tick).
     */
    static JsonObject film(JsonObject args, Commands.News news) throws Exception {
        Path folder = Path.of(Json.text(args, "folder", ""));
        if (!folder.isAbsolute()) {
            throw new Eyes.Refused("folder must be a full path");
        }
        Film made = new Film();
        made.folder = Files.createDirectories(folder);
        made.fps = (int) Math.clamp(Json.number(args, "fps", 20), 1, 60);
        made.total = (int) Math.max(1, Math.round(Math.clamp(Json.number(args, "seconds", 3), 0.05, 120) * made.fps));
        if (args.has("path")) {
            made.path = new ArrayList<>();
            for (String part : Json.text(args, "path", "").split(";")) {
                double[] p = Json.numbers(Json.of("path", part), "path", 5);
                made.path.add(new Pose(p[0], p[1], p[2], (float) p[3], (float) p[4]));
            }
            if (made.path.size() < 2) {
                throw new Eyes.Refused("path needs two or more camera places, separated by ;");
            }
            Eyes.call(Look::player);
        }
        synchronized (ONE_AT_A_TIME) {
            Eyes.HURRY.incrementAndGet();
            float before = 20;
            float rate = 20;
            boolean asked = false;
            try (View view = View.open(args)) {
                if (made.path != null) {
                    made.pose();
                }
                settle(Json.number(args, "settle", 8));
                double cost = cost();
                boolean mayAsk = Json.flag(args, "slow_server", true) && Eyes.call(Lens::mayChangeTicks);
                if (Look.game().level != null) {
                    before = Eyes.call(() -> Look.game().level.tickRateManager().tickrate());
                    rate = before;
                    float wanted = (float) Math.clamp(Math.floor(1000.0 * 20 / made.fps / (cost * 1.35) * 10) / 10, 1, 20);
                    if (mayAsk && wanted < before) {
                        asked = true;
                        rate = askTickRate(wanted);
                    }
                }
                made.step = 20.0 / made.fps * 1000 / Math.min(20, Math.max(1, rate));
                try {
                    film = made;
                    Eyes.waitFrames(1);
                    news.tell("recording");
                    made.done.get((long) (made.total * made.step / 1000 * 4) + 60, TimeUnit.SECONDS);
                    for (var write : made.writes) {
                        Eyes.result(write, Eyes.PATIENCE);
                    }
                } finally {
                    film = null;
                    made.pens.shutdown();
                    if (asked) {
                        askTickRate(before);
                    }
                }
                Window window = Look.game().getWindow();
                return Json.of("folder", folder, "frames", made.total, "fps", made.fps, "width", window.getWidth(), "height", window.getHeight(),
                    "draw_ms", cost, "server_ticks_per_second", rate, "real_seconds", (System.nanoTime() - made.started) / 1e9,
                    "late_ms", made.lateBy > 4000 / Math.max(1, rate) ? made.lateBy : null);
            } finally {
                Eyes.HURRY.decrementAndGet();
            }
        }
    }

    /** Milliseconds one picture takes, copying included: the slower of drawing and writing. */
    private static double cost() throws Exception {
        List<CompletableFuture<BufferedImage>> copies = new ArrayList<>();
        long start = System.nanoTime();
        for (int i = 0; i < 8; i++) {
            copies.add(Eyes.call(Lens::capture));
            Eyes.waitFrames(1);
        }
        double each = (System.nanoTime() - start) / 8e6;
        for (var copy : copies) {
            Eyes.result(copy, Eyes.PATIENCE);
        }
        return each;
    }

    private static boolean mayChangeTicks() {
        Minecraft game = Look.game();
        CommandNode<?> tick = game.player == null ? null : Port.commands().getChild("tick");
        return tick != null && tick.getChild("rate") != null;
    }

    public static boolean ownAnswer(net.minecraft.network.chat.Component message) {
        return System.currentTimeMillis() < tickAnswersUntil && message.getContents() instanceof net.minecraft.network.chat.contents.TranslatableContents words
            && words.getKey().equals("commands.tick.rate.success");
    }

    private static float askTickRate(float wanted) throws Exception {
        tickAnswersUntil = System.currentTimeMillis() + 5000;
        Eyes.call(() -> {
            Look.player().connection.sendCommand("tick rate " + String.format(Locale.ROOT, "%.1f", wanted));
            return null;
        });
        for (int i = 0; i < 40; i++) {
            Thread.sleep(50);
            float now = Eyes.call(() -> Look.game().level == null ? 20 : Look.game().level.tickRateManager().tickrate());
            if (Math.abs(now - wanted) < 0.06) {
                return now;
            }
        }
        return Eyes.call(() -> Look.game().level == null ? 20f : Look.game().level.tickRateManager().tickrate());
    }

    // ------------------------------------------------------------ contact sheet
    static JsonObject sheet(JsonObject args) throws Exception {
        Path file = target(args);
        List<BufferedImage> pictures = new ArrayList<>();
        List<String> labels = new ArrayList<>();
        int width = (int) Math.clamp(Json.number(args, "width", 480), 80, 1920);
        if (!args.has("pictures") || !args.get("pictures").isJsonArray()) {
            throw new Eyes.Refused("pictures must be a list of {file, label}");
        }
        for (JsonElement one : args.getAsJsonArray("pictures")) {
            JsonObject entry = one.getAsJsonObject();
            BufferedImage image = ImageIO.read(Path.of(Json.text(entry, "file", "")).toFile());
            if (image != null) {
                pictures.add(scaled(image, width, Math.max(1, image.getHeight() * width / image.getWidth())));
                labels.add(Json.text(entry, "label", ""));
            }
        }
        if (pictures.isEmpty()) {
            throw new Eyes.Refused("no picture could be read");
        }
        int columns = (int) Math.clamp(Json.number(args, "columns", Math.ceil(Math.sqrt(pictures.size()))), 1, 12);
        int gap = 8;
        int band = 22;
        int rows = (pictures.size() + columns - 1) / columns;
        int[] tall = new int[rows];
        for (int i = 0; i < pictures.size(); i++) {
            tall[i / columns] = Math.max(tall[i / columns], pictures.get(i).getHeight() + band);
        }
        int height = gap;
        for (int row : tall) {
            height += row + gap;
        }
        BufferedImage out = new BufferedImage(gap + Math.min(columns, pictures.size()) * (width + gap), height, BufferedImage.TYPE_INT_RGB);
        Graphics2D pen = out.createGraphics();
        pen.setColor(new Color(0x1B1D21));
        pen.fillRect(0, 0, out.getWidth(), out.getHeight());
        int y = gap;
        for (int i = 0; i < pictures.size(); i++) {
            int x = gap + i % columns * (width + gap);
            pen.drawImage(pictures.get(i), x, y + band, null);
            label(pen, labels.get(i), x + 2, y + 15);
            y += i % columns == columns - 1 ? tall[i / columns] + gap : 0;
        }
        pen.dispose();
        long bytes = write(out, file, (float) Json.number(args, "quality", 0.8));
        return Json.of("file", file, "width", out.getWidth(), "height", out.getHeight(), "bytes", bytes);
    }

    private static void label(Graphics2D pen, String text, int x, int y) {
        try {
            pen.setColor(new Color(0xE8E4DA));
            pen.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
            pen.setFont(new Font(Font.SANS_SERIF, Font.PLAIN, 13));
            pen.drawString(text, x, y);
        } catch (RuntimeException | LinkageError noFonts) {
            // a computer without any font still gets the pictures
        }
    }
}
