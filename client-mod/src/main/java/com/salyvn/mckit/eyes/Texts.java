package com.salyvn.mckit.eyes;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.navigation.ScreenRectangle;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.Style;
import net.minecraft.util.FormattedCharSequence;
import org.joml.Matrix3x2fc;
import org.joml.Vector2f;

/** Words as a reader sees them: server texts are full of icon characters, colour codes and small capitals. */
public final class Texts {
    private static final String SMALL_CAPITALS = "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡxʏᴢ";

    /** One line of text in the picture. left, right and middle are in interface pixels; part says what drew it: hud, window or top. */
    record Drawn(String text, float left, float right, float middle, FormattedCharSequence line, Font font, Matrix3x2fc pose, int x, int y, String part) {
    }

    private static volatile CompletableFuture<List<Drawn>> asked;
    private static CompletableFuture<List<Drawn>> open;
    private static List<Drawn> lines;
    private static String part = "hud";

    private Texts() {
    }

    static String plain(Component text) {
        return text == null ? null : clean(text.getString());
    }

    /** Without icon characters (private use), colour codes and line breaks. */
    static String clean(String raw) {
        StringBuilder out = new StringBuilder(raw.length());
        for (int i = 0; i < raw.length(); ) {
            int c = raw.codePointAt(i);
            i += Character.charCount(c);
            if (c == '§') {
                i += i < raw.length() ? Character.charCount(raw.codePointAt(i)) : 0;
            } else if (icon(c)) {
                continue;
            } else {
                out.appendCodePoint(Character.isWhitespace(c) || Character.isISOControl(c) ? ' ' : c);
            }
        }
        return out.toString().strip();
    }

    static boolean icon(int c) {
        return Character.getType(c) == Character.PRIVATE_USE || Character.getType(c) == Character.UNASSIGNED;
    }

    /** The icon characters of a text as \\uXXXX, or null when it has none: they say which picture of the pack was used. */
    static String icons(Component text) {
        StringBuilder out = new StringBuilder();
        text.getString().codePoints().filter(Texts::icon).limit(40).forEach(c -> out.append(c > 0xFFFF ? "\\u{%X}".formatted(c) : "\\u%04X".formatted(c)));
        return out.isEmpty() ? null : out.toString();
    }

    static String fold(String text) {
        String lower = Normalizer.normalize(clean(text), Normalizer.Form.NFC).toLowerCase(Locale.ROOT);
        StringBuilder out = new StringBuilder(lower.length());
        for (char c : lower.toCharArray()) {
            int at = SMALL_CAPITALS.indexOf(c);
            out.append(at >= 0 ? (char) ('a' + at) : c);
        }
        return out.toString().replaceAll("\\s+", " ").strip();
    }

    static boolean contains(String text, String wanted) {
        return text != null && fold(text).contains(fold(wanted));
    }

    // ------------------------------------------------------------ the texts of one picture
    /** Every text the next picture draws, in drawing order. For command threads. */
    static List<Drawn> onScreen() throws Exception {
        CompletableFuture<List<Drawn>> mine;
        synchronized (Texts.class) {
            if (asked == null) {
                asked = new CompletableFuture<>();
            }
            mine = asked;
        }
        return Eyes.result(mine, Eyes.PATIENCE);
    }

    static synchronized boolean wanted() {
        return asked != null || open != null;
    }

    static void afterFrame() {
        if (open != null) {
            open.complete(lines);
        }
        synchronized (Texts.class) {
            open = asked;
            asked = null;
        }
        lines = open == null ? null : new ArrayList<>();
        part = "hud";
    }

    /** From here on the game draws the open window, and then what lies above it. */
    public static void nowDraws(String next) {
        part = next;
    }

    /** Called for every text of the interface, whoever draws it. */
    public static void drawn(Font font, FormattedCharSequence line, Matrix3x2fc pose, int x, int y, ScreenRectangle window) {
        if (lines == null) {
            return;
        }
        String text = plain(line);
        if (text.isEmpty()) {
            return;
        }
        Vector2f from = pose.transformPosition(new Vector2f(x, y));
        Vector2f to = pose.transformPosition(new Vector2f(x + font.width(line), y + 8));
        float middle = (from.y + to.y) / 2;
        if (window != null && (middle < window.top() || middle > window.bottom() || to.x < window.left() || from.x > window.right())) {
            return;                                             // scrolled out of view
        }
        lines.add(new Drawn(text, from.x, to.x, middle, line, font, pose, x, y, part));
    }

    /** Where in this line the words stand, so that a click hits the link and not its neighbour. Null when they are not in it. */
    static float[] find(Drawn line, String wanted) {
        List<Integer> codes = new ArrayList<>();
        List<Style> styles = new ArrayList<>();
        line.line().accept((index, style, c) -> {
            codes.add(c);
            styles.add(style);
            return true;
        });
        String goal = fold(wanted);
        if (goal.isEmpty() || !fold(line.text()).contains(goal)) {
            return null;
        }
        int first = 0;
        int last = codes.size();
        while (first < last && fold(piece(codes, first + 1, last)).contains(goal)) {
            first++;
        }
        while (last > first && fold(piece(codes, first, last - 1)).contains(goal)) {
            last--;
        }
        float scale = line.pose().m00();
        float before = line.font().width(sequence(codes, styles, 0, first)) * scale;
        float width = line.font().width(sequence(codes, styles, first, last)) * scale;
        return new float[] {line.left() + before + width / 2, line.middle()};
    }

    private static String piece(List<Integer> codes, int from, int to) {
        StringBuilder out = new StringBuilder();
        codes.subList(from, to).forEach(out::appendCodePoint);
        return out.toString();
    }

    private static FormattedCharSequence sequence(List<Integer> codes, List<Style> styles, int from, int to) {
        List<FormattedCharSequence> parts = new ArrayList<>();
        for (int i = from; i < to; i++) {
            parts.add(FormattedCharSequence.codepoint(codes.get(i), styles.get(i)));
        }
        return FormattedCharSequence.composite(parts);
    }

    /** The separate pieces of a text as its author wrote them, without icons: a drawn page is one text of many pieces. */
    static List<String> pieces(Component text) {
        List<String> out = new ArrayList<>();
        if (text != null) {
            Port.pieces(text, piece -> {
                String words = clean(piece);
                if (!words.isEmpty()) {
                    out.add(words);
                }
            });
        }
        return out;
    }

    /** Line by line, empty lines left out. */
    static List<String> lines(Component text) {
        return text == null ? List.of() : text.getString().lines().map(Texts::clean).filter(line -> !line.isEmpty()).toList();
    }

    static String plain(FormattedCharSequence line) {
        StringBuilder raw = new StringBuilder();
        line.accept((index, style, c) -> {
            raw.appendCodePoint(c);
            return true;
        });
        return clean(raw.toString());
    }

    static JsonObject json(List<Drawn> lines) {
        JsonArray array = new JsonArray();
        String last = "";
        for (Drawn line : lines) {
            boolean[] link = {false};
            line.line().accept((index, style, c) -> {
                link[0] |= style.getClickEvent() != null;
                return !link[0];
            });
            JsonObject one = Json.of("text", line.text(), "x", Math.round((line.left() + line.right()) / 2), "y", Math.round(line.middle()), "left", Math.round(line.left()), "right", Math.round(line.right()),
                "link", link[0] ? true : null);
            String key = one.toString();
            if (!key.equals(last)) {                            // shadows and outlines draw the same words again
                array.add(one);
            }
            last = key;
        }
        return Json.of("texts", array);
    }
}
