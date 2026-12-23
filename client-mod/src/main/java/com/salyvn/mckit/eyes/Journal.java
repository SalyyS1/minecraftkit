package com.salyvn.mckit.eyes;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.function.Predicate;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import net.minecraft.network.chat.Component;
import org.apache.logging.log4j.Level;
import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.core.LogEvent;
import org.apache.logging.log4j.core.Logger;
import org.apache.logging.log4j.core.appender.AbstractAppender;
import org.apache.logging.log4j.core.config.Configurator;
import org.apache.logging.log4j.core.config.Property;

/** What happened while nobody looked: messages of the server, and warnings of the client with the file that caused them. */
public final class Journal {
    /** kind: chat, title, subtitle, actionbar. */
    record Said(long number, long time, String kind, String text) {
    }

    private static final class Trouble {
        long last;
        int count;
        String kind;
        String level;
        String message;
        Set<String> files;
    }

    private static final int KEEP = 400;
    private static final Pattern FILE = Pattern.compile("(?<![\\w/.])(?!pack:|java:|http:|https:)[a-z][a-z0-9_.-]*:[a-z0-9_./-]*[a-z0-9_](?![\\w:])");
    /** Lines every 1.21.11 client writes without an account, without a sound card or with the small set of game files. */
    private static final Pattern NOISE = Pattern.compile("profile key pair|user properties|Realms|realms|yggdrasil|authentication servers|"
        + "Missing sound for event|Disconnecting VANILLA connection|sounds?/[\\w/.-]+\\.ogg does not exist|minecraft:sounds/|OpenAL|sound device|Error starting SoundSystem|"
        + "Failed to verify authentication|narrator|flite|Ambiguity between arguments|telemetry|Method overwrite conflict|libflite|"
        + "Shader rendertype_entity_translucent_emissive could not find sampler|Reference map .* could not be read|"
        + "@Mixin target .* was not found|Error loading class|GL ERROR ####|^@ Render$|Standard cursor shape|"
        + "^Existing file .* had mismatched hash|post effect does not exist: minecraft:end_of_frame", Pattern.CASE_INSENSITIVE);

    private static final Deque<Said> SAID = new ArrayDeque<>();
    private static final Map<String, Trouble> TROUBLES = new LinkedHashMap<>();
    private static final Map<UUID, String> PACKS = new LinkedHashMap<>();
    private static long number;
    private static long saidRead;
    private static long troubleRead;
    private static long hidden;
    /** A repeated problem is counted anew after this number, so a reload tells what it brought and not the sum of all reloads. */
    private static long countFrom;
    /** Messages after this number answer the last thing the assistant did. */
    private static long lastAction;

    private Journal() {
    }

    // ------------------------------------------------------------ writing
    public static synchronized void said(String kind, Component message) {
        String text = Texts.plain(message);
        if (text == null || text.isEmpty()) {
            return;
        }
        Said newest = SAID.peekLast();
        if (kind.equals("actionbar") && newest != null && newest.kind().equals(kind) && newest.text().equals(text)) {
            return;                                             // servers send the action bar again and again to keep it visible
        }
        Events.said(kind, message, text);
        SAID.addLast(new Said(++number, System.currentTimeMillis(), kind, text));
        if (SAID.size() > KEEP) {
            SAID.removeFirst();
        }
    }

    public static synchronized void packAnswer(UUID id, String answer) {
        PACKS.remove(id);
        PACKS.put(id, answer);
        if (PACKS.size() > 50) {
            PACKS.remove(PACKS.keySet().iterator().next());
        }
    }

    static void listen() {
        AbstractAppender appender = new AbstractAppender("MCKitEyes", null, null, true, Property.EMPTY_ARRAY) {
            @Override
            public void append(LogEvent event) {
                StringBuilder text = new StringBuilder(event.getMessage().getFormattedMessage());
                String before = text.toString();
                for (Throwable cause = event.getThrown(); cause != null; cause = cause.getCause()) {
                    if (cause.getMessage() != null && !before.contains(cause.getMessage())) {
                        text.append(" | ").append(cause.getMessage());
                        before = text.toString();
                    }
                }
                trouble(event.getLevel().name().toLowerCase(Locale.ROOT), text.toString(), event.getLoggerName());
            }
        };
        appender.start();
        if (Eyes.NO_SOUNDS) {
            // Without sound files the game writes 1800 warnings at every loading, one by one to the disk: up to a minute on a busy computer.
            Configurator.setLevel(net.minecraft.client.sounds.SoundEngine.class.getName(), Level.ERROR);
        }
        ((Logger) LogManager.getRootLogger()).get().addAppender(appender, Level.WARN, null);
    }

    private static synchronized void trouble(String level, String message, String logger) {
        number++;
        if (NOISE.matcher(message).find()) {
            hidden++;
            return;
        }
        String text = message.length() > 1500 ? message.substring(0, 1500) + " ..." : message;
        Trouble trouble = TROUBLES.computeIfAbsent(text, key -> {
            Trouble fresh = new Trouble();
            fresh.level = level;
            fresh.message = text;
            fresh.kind = kind(text, logger == null ? "" : logger);
            fresh.files = new LinkedHashSet<>();
            Matcher names = FILE.matcher(text);
            while (names.find() && fresh.files.size() < 12) {
                fresh.files.add(names.group());
            }
            return fresh;
        });
        trouble.count = trouble.last <= Math.max(troubleRead, countFrom) ? 1 : trouble.count + 1;
        trouble.last = number;
        if (TROUBLES.size() > KEEP) {
            TROUBLES.remove(TROUBLES.keySet().iterator().next());
        }
    }

    /** The first word that fits decides; a missing texture of a model is a texture problem. */
    static String kind(String message, String logger) {
        String text = message.toLowerCase(Locale.ROOT);
        String[][] table = {
            {"shader", "shader|glsl|pipeline|post chain|post_effect|uniform|sampler"},
            {"font", "font|glyph|codepoint"},
            {"texture", "texture|sprite|atlas|mip ?level|\\.png|palette"},
            {"model", "model|blockstate|bake"},
            {"sound", "sound|\\.ogg"},
            {"pack", "resource ?pack|pack\\.mcmeta|\\bpacks?\\b|download|\\.json|metadata|language"},
            {"network", "connection|disconnect|packet|netty|timed out"},
        };
        for (String[] row : table) {
            if (Pattern.compile(row[1]).matcher(text).find()) {
                return row[0];
            }
        }
        return logger.contains("Shader") ? "shader" : logger.contains("odel") ? "model" : "other";
    }

    // ------------------------------------------------------------ reading
    static synchronized void action() {
        Events.action();
        lastAction = number;
    }

    static synchronized long now() {
        countFrom = number;
        return number;
    }

    static synchronized boolean heard(Predicate<Said> wanted) {
        return SAID.stream().anyMatch(said -> said.number() > lastAction && wanted.test(said));
    }

    /** Messages since the last time somebody asked, or the last `last` ones. */
    static synchronized JsonArray messages(int last, boolean keep) {
        List<Said> chosen = new ArrayList<>(SAID);
        if (last > 0) {
            chosen = chosen.subList(Math.max(0, chosen.size() - last), chosen.size());
        } else {
            chosen.removeIf(said -> said.number() <= saidRead);
        }
        if (!keep) {
            saidRead = number;
        }
        long now = System.currentTimeMillis();
        return Json.list(chosen.stream().map(said -> Json.of("kind", said.kind(), "text", said.text(), "seconds_ago", (now - said.time()) / 100 / 10.0)).toList());
    }

    static synchronized JsonObject packs() {
        JsonObject out = new JsonObject();
        PACKS.forEach((id, answer) -> out.addProperty(id.toString(), answer));
        return out;
    }

    /** since: -1 = what is new since the last call, otherwise everything after that number. */
    static synchronized JsonObject troubles(long since) {
        long from = since < 0 ? troubleRead : since;
        JsonArray list = new JsonArray();
        Map<String, Integer> sums = new LinkedHashMap<>();
        for (Trouble trouble : TROUBLES.values()) {
            if (trouble.last > from) {
                list.add(Json.of("level", trouble.level, "kind", trouble.kind, "files", trouble.files, "count", trouble.count, "message", trouble.message));
                sums.merge(trouble.kind, 1, Integer::sum);
            }
        }
        if (since < 0) {
            troubleRead = number;
        }
        JsonObject kinds = new JsonObject();
        sums.forEach(kinds::addProperty);
        return Json.of("problems", list, "kinds", kinds, "hidden_routine_lines", hidden);
    }
}
