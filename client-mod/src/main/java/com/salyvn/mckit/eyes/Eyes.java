package com.salyvn.mckit.eyes;

import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.BooleanSupplier;
import net.fabricmc.api.ClientModInitializer;
import net.minecraft.client.Minecraft;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * MCKit Eyes: the game client an AI assistant can look through and use.
 * This class starts the control port and connects its threads with the game thread; commands are in {@link Commands}.
 */
public final class Eyes implements ClientModInitializer {
    public static final Logger LOG = LoggerFactory.getLogger("mckit_eyes");
    private static final int REST_FRAMES = Integer.getInteger("mckit.eyes.rest-fps", 6);
    private static final int WORK_FRAMES = 30;
    private static final long IDLE_EXIT = Long.getLong("mckit.eyes.idle-exit", 0) * 60_000L;

    private static final Object BEAT = new Object();
    private static final List<BooleanSupplier> EACH_TICK = new CopyOnWriteArrayList<>();
    /** Commands that need pictures as fast as possible (shot, film, perf). */
    static final AtomicInteger HURRY = new AtomicInteger();
    /** Commands that need pictures at all. Without one an invisible client only counts its ticks, which costs almost nothing. */
    static final AtomicInteger DRAWING = new AtomicInteger();
    private static final boolean INVISIBLE = Boolean.getBoolean("mckit.eyes.invisible");
    private static long lastPicture;
    private static boolean untidy;
    static final AtomicInteger WORKING = new AtomicInteger();
    static volatile long lastCommand = System.currentTimeMillis();
    private static volatile long frame;
    private static volatile long tick;
    private static ControlServer server;

    /** A command that cannot be done, with a sentence for whoever asked. */
    static final class Refused extends Exception {
        Refused(String message) {
            super(message);
        }
    }

    @Override
    public void onInitializeClient() {
        System.setProperty("java.awt.headless", "true");        // pictures are written with Java2D, never shown with it
        Journal.listen();
        try {
            server = new ControlServer(Minecraft.getInstance().gameDirectory.toPath());
        } catch (java.io.IOException error) {
            LOG.error("The control port could not be opened", error);
        }
    }

    public static void close() {
        if (server != null) {
            server.close();
        }
    }

    // ------------------------------------------------------------ called by the game, on the game thread
    public static void beforeTick() {
        tick++;
        for (BooleanSupplier task : EACH_TICK) {
            if (!task.getAsBoolean()) {
                EACH_TICK.remove(task);
            }
        }
    }

    public static void afterFrame() {
        if (!Minecraft.getInstance().noRender) {
            lastPicture = System.currentTimeMillis();
            Texts.afterFrame();
        }
        Minecraft.getInstance().noRender = nobodyLooks();
        Lens.afterFrame();
        synchronized (BEAT) {
            frame++;
            BEAT.notifyAll();
        }
        // Loading packs leaves a few hundred megabytes behind that Java would keep. Give them back when nobody waits.
        if (Minecraft.getInstance().getOverlay() != null) {
            untidy = true;
        } else if (untidy && INVISIBLE && WORKING.get() == 0) {
            untidy = false;
            System.gc();
        }
        if (IDLE_EXIT > 0 && WORKING.get() == 0 && System.currentTimeMillis() - lastCommand > IDLE_EXIT) {
            LOG.info("No command for a long time: the client closes itself");
            Minecraft.getInstance().stop();
        }
    }

    /** Every two seconds a picture is drawn anyway: it builds the chunks that arrived, so the next shot is quick. */
    private static boolean nobodyLooks() {
        Minecraft game = Minecraft.getInstance();
        return INVISIBLE && HURRY.get() == 0 && DRAWING.get() == 0 && !Texts.wanted() && game.getOverlay() == null && game.isGameLoadFinished()
            && !(game.screen instanceof net.minecraft.client.gui.screens.LevelLoadingScreen) && System.currentTimeMillis() - lastPicture < 2000;
    }

    public static int frameLimit(int limit) {
        if (HURRY.get() > 0) {
            return 1000;                                        // 260 and more means no limit
        }
        boolean work = WORKING.get() > 0 || System.currentTimeMillis() - lastCommand < 1500 || Minecraft.getInstance().getOverlay() != null;
        return server == null ? limit : Math.min(limit, work ? WORK_FRAMES : REST_FRAMES);
    }

    // ------------------------------------------------------------ called by the command threads
    static <T> T call(Callable<T> task) throws Exception {
        CompletableFuture<T> answer = new CompletableFuture<>();
        Minecraft.getInstance().execute(() -> {
            try {
                answer.complete(task.call());
            } catch (Throwable error) {
                answer.completeExceptionally(error);
            }
        });
        return result(answer, 60);
    }

    static <T> T result(CompletableFuture<T> answer, int seconds) throws Exception {
        try {
            return answer.get(seconds, TimeUnit.SECONDS);
        } catch (TimeoutException late) {
            throw new Refused("the game did not react for " + seconds + " s: it is loading something big or hangs");
        } catch (ExecutionException error) {
            if (error.getCause() instanceof Exception cause) {
                throw cause;
            }
            throw error;
        }
    }

    /** Runs before every game tick until it returns false. */
    static void eachTick(BooleanSupplier task) {
        EACH_TICK.add(task);
    }

    static long frame() {
        return frame;
    }

    static long tick() {
        return tick;
    }

    static void waitFrames(int count) throws Exception {
        waitFor(frame + count, false);
    }

    static void waitTicks(int count) throws Exception {
        waitFor(tick + count, true);
    }

    /** Waits for pictures that are really drawn. */
    static void waitPictures(int count) throws Exception {
        DRAWING.incrementAndGet();
        try {
            waitFrames(count + 1);                              // the frame that runs now may have been started without a picture
        } finally {
            DRAWING.decrementAndGet();
        }
    }

    private static void waitFor(long goal, boolean ticks) throws Exception {
        long end = System.currentTimeMillis() + 60_000;
        synchronized (BEAT) {
            while ((ticks ? tick : frame) < goal) {
                BEAT.wait(500);
                if (System.currentTimeMillis() > end) {
                    throw new Refused("the game drew no picture for 60 s");
                }
            }
        }
    }
}
