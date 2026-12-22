package io.github.salyys1.seasons.qaprobe;

import com.destroystokyo.paper.event.server.ServerTickEndEvent;
import com.destroystokyo.paper.event.server.ServerTickStartEvent;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import org.bukkit.Bukkit;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.HandlerList;
import org.bukkit.event.Listener;
import org.bukkit.plugin.RegisteredListener;
import org.bukkit.plugin.java.JavaPlugin;

/** Records what a log cannot show: every tick time, what blocked the main thread, and listener counts per plugin. */
public final class QaProbe extends JavaPlugin implements Listener {
    private static final long STALL_NANOS = 120_000_000L; // one 50 ms tick plus 70 ms
    private static final int MAX_TICKS = 72_000;          // one hour

    private final List<long[]> ticks = new ArrayList<>(); // {epoch ms, tick work in µs, start-to-start gap in µs}
    private final List<String> marks = new ArrayList<>();
    private final Map<String, Integer> stalls = new LinkedHashMap<>();
    private volatile long tickStart;
    private volatile boolean running = true;
    private long gapMicros;

    @Override
    public void onEnable() {
        getServer().getPluginManager().registerEvents(this, this);
        Thread main = Thread.currentThread();
        Thread watcher = new Thread(() -> watch(main), "SeasonQaProbe-watcher");
        watcher.setDaemon(true);
        // The first tick starts the clock, so world loading is not counted as a stall.
        watcher.start();
    }

    @Override
    public void onDisable() {
        running = false;
    }

    private void watch(Thread main) {
        while (running) {
            try {
                Thread.sleep(20);
            } catch (InterruptedException e) {
                return;
            }
            long start = tickStart;
            if (start == 0 || System.nanoTime() - start < STALL_NANOS) {
                continue;
            }
            StringBuilder trace = new StringBuilder();
            StackTraceElement[] frames = main.getStackTrace();
            for (int i = 0; i < Math.min(frames.length, 60); i++) {
                trace.append(frames[i].getClassName()).append('#').append(frames[i].getMethodName()).append(':').append(frames[i].getLineNumber()).append('\n');
            }
            synchronized (stalls) {
                if (stalls.size() < 400 || stalls.containsKey(trace.toString())) {
                    stalls.merge(trace.toString(), 1, Integer::sum);
                }
            }
        }
    }

    @EventHandler(priority = EventPriority.LOWEST)
    public void onTickStart(ServerTickStartEvent event) {
        long now = System.nanoTime();
        gapMicros = tickStart == 0 ? 0 : (now - tickStart) / 1000;
        tickStart = now;
    }

    @EventHandler(priority = EventPriority.MONITOR)
    public void onTickEnd(ServerTickEndEvent event) {
        if (ticks.size() < MAX_TICKS) {
            ticks.add(new long[] {System.currentTimeMillis(), Math.round(event.getTickDuration() * 1000), gapMicros});
        }
    }

    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (args.length == 2 && args[0].equals("mark")) {
            marks.add(snapshot(args[1]));
            sender.sendMessage("marked " + args[1]);
            return true;
        }
        if (args.length == 1 && args[0].equals("dump")) {
            try {
                Path file = getDataFolder().toPath().resolve("probe.json");
                Files.createDirectories(file.getParent());
                Files.writeString(file, dump());
                sender.sendMessage("dumped");
            } catch (IOException e) {
                sender.sendMessage("dump failed: " + e.getMessage());
            }
            return true;
        }
        return false;
    }

    private String snapshot(String label) {
        Map<String, Integer> listeners = new TreeMap<>();
        for (HandlerList list : HandlerList.getHandlerLists()) {
            for (RegisteredListener r : list.getRegisteredListeners()) {
                listeners.merge(r.getPlugin().getName(), 1, Integer::sum);
            }
        }
        Map<String, Integer> tasks = new TreeMap<>();
        Bukkit.getScheduler().getPendingTasks().forEach(t -> tasks.merge(t.getOwner().getName(), 1, Integer::sum));
        Runtime rt = Runtime.getRuntime();
        return "{\"label\":" + quote(label) + ",\"ms\":" + System.currentTimeMillis() + ",\"players\":" + Bukkit.getOnlinePlayers().size()
            + ",\"tps\":" + Bukkit.getTPS()[0] + ",\"heap_mb\":" + (rt.totalMemory() - rt.freeMemory()) / 1_048_576
            + ",\"listeners\":" + counts(listeners) + ",\"tasks\":" + counts(tasks) + "}";
    }

    private String dump() {
        StringBuilder out = new StringBuilder("{\"plugins\":{");
        String comma = "";
        for (var p : getServer().getPluginManager().getPlugins()) {
            out.append(comma).append(quote(p.getName())).append(":").append(p.isEnabled());
            comma = ",";
        }
        out.append("},\"marks\":[").append(String.join(",", marks)).append("],\"stalls\":[");
        comma = "";
        synchronized (stalls) {
            for (Map.Entry<String, Integer> e : stalls.entrySet()) {
                out.append(comma).append("{\"samples\":").append(e.getValue()).append(",\"trace\":").append(quote(e.getKey())).append('}');
                comma = ",";
            }
        }
        out.append("],\"ticks\":[");
        comma = "";
        for (long[] t : ticks) {
            out.append(comma).append('[').append(t[0]).append(',').append(t[1]).append(',').append(t[2]).append(']');
            comma = ",";
        }
        return out.append("]}").toString();
    }

    private static String counts(Map<String, Integer> map) {
        List<String> parts = new ArrayList<>();
        map.forEach((k, v) -> parts.add(quote(k) + ":" + v));
        return "{" + String.join(",", parts) + "}";
    }

    private static String quote(String s) {
        return "\"" + s.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n").replace("\r", "") + "\"";
    }
}
