package io.github.salyys1.bossstage.data;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParseException;
import com.google.gson.JsonParser;
import io.github.salyys1.bossstage.shape.Shape;
import java.io.Reader;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;

/** Reads a boss file and says exactly which field is wrong. */
public final class BossReader {
    private BossReader() {
    }

    public static BossSpec read(Reader source) {
        JsonElement root;
        try {
            root = JsonParser.parseReader(source);
        } catch (JsonParseException broken) {
            throw new IllegalArgumentException("not valid JSON: " + broken.getMessage(), broken);
        }
        if (!root.isJsonObject()) {
            throw new IllegalArgumentException("the file must hold one JSON object");
        }
        JsonObject json = root.getAsJsonObject();
        String id = text(json, "id", null);
        JsonArray box = array(json, "hitbox");
        if (box.size() != 2) {
            throw new IllegalArgumentException("hitbox needs [width, height]");
        }
        List<SkillSpec> skills = new ArrayList<>();
        for (JsonElement skill : array(json, "skills")) {
            skills.add(skill(skill.getAsJsonObject()));
        }
        double speed = number(json, "speed", 0.23);
        return new BossSpec(id, words(json, "name", id), words(json, "title", ""), positive(json, "scale", 1),
                box.get(0).getAsDouble(), box.get(1).getAsDouble(), positive(json, "health", 300), speed,
                positive(json, "walk_speed", naturalSpeed(speed)), color(text(json, "bar", "#D9422B")),
                new SecondForm(number(json, "phase2_at", 0),
                text(json, "phase2_clip", "phase2"), text(json, "phase2_clips", "rage"), texts(json, "phase2_show"), texts(json, "phase2_hide")), skills);
    }

    /** Blocks per second of a vanilla mob with this speed attribute on normal ground. */
    static double naturalSpeed(double attribute) {
        return Math.max(0.5, attribute * attribute / 0.454 * 20);
    }

    private static SkillSpec skill(JsonObject json) {
        String id = text(json, "id", null);
        double length = positive(json, "length", 2);
        JsonArray range = array(json, "range");
        List<HitSpec> hits = new ArrayList<>();
        for (JsonElement hit : array(json, "hits")) {
            try {
                hits.add(hit(hit.getAsJsonObject()));
            } catch (IllegalArgumentException wrong) {
                throw new IllegalArgumentException(id + ": " + wrong.getMessage(), wrong);
            }
        }
        hits.sort(Comparator.comparingDouble(HitSpec::at));
        if (!hits.isEmpty() && hits.getLast().at() > length) {
            throw new IllegalArgumentException(id + ": a hit at " + hits.getLast().at() + " s is later than the end of the clip");
        }
        return new SkillSpec(id, text(json, "was", ""), words(json, "name", id), text(json, "clip", id), length, number(json, "cooldown", 6),
                range.get(0).getAsDouble(), range.get(1).getAsDouble(), (int) number(json, "phase", 1), charge(json.get("charge")), hits);
    }

    private static Charge charge(JsonElement value) {
        if (value == null) {
            return null;
        }
        return new Charge(text(value.getAsJsonObject(), "from", null), text(value.getAsJsonObject(), "particle", null));
    }

    private static HitSpec hit(JsonObject json) {
        Shape shape = choice(Shape.class, text(json, "shape", null));
        boolean round = shape != Shape.LANE && shape != Shape.SELF;
        return new HitSpec(number(json, "at", 0), shape,
                round ? positive(json, "radius", 3) : number(json, "radius", 0),
                positive(json, "width", 2), positive(json, "length", 8), positive(json, "angle", 70),
                number(json, "damage", 0), number(json, "push", 0), number(json, "lift", 0),
                choice(Effect.class, text(json, "effect", "none")), text(json, "particle", ""), text(json, "sound", ""));
    }

    private static <E extends Enum<E>> E choice(Class<E> type, String value) {
        try {
            return Enum.valueOf(type, value.toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException unknown) {
            throw new IllegalArgumentException("unknown " + type.getSimpleName().toLowerCase(Locale.ROOT) + " \"" + value + "\"", unknown);
        }
    }

    private static int color(String hex) {
        try {
            return Integer.parseInt(hex.replace("#", ""), 16) & 0xFFFFFF;
        } catch (NumberFormatException wrong) {
            throw new IllegalArgumentException("bar must look like #RRGGBB, not " + hex, wrong);
        }
    }

    private static LocalText words(JsonObject json, String key, String fallback) {
        JsonElement value = json.get(key);
        if (value == null) {
            return new LocalText(fallback, fallback);
        }
        if (value.isJsonPrimitive()) {
            return new LocalText(value.getAsString(), value.getAsString());
        }
        String en = text(value.getAsJsonObject(), "en", fallback);
        return new LocalText(en, text(value.getAsJsonObject(), "vi", en));
    }

    private static String text(JsonObject json, String key, String fallback) {
        JsonElement value = json.get(key);
        if (value != null) {
            return value.getAsString();
        }
        if (fallback == null) {
            throw new IllegalArgumentException("\"" + key + "\" is missing");
        }
        return fallback;
    }

    private static List<String> texts(JsonObject json, String key) {
        return json.has(key) ? array(json, key).asList().stream().map(JsonElement::getAsString).toList() : List.of();
    }

    private static double number(JsonObject json, String key, double fallback) {
        JsonElement value = json.get(key);
        return value == null ? fallback : value.getAsDouble();
    }

    private static double positive(JsonObject json, String key, double fallback) {
        double value = number(json, key, fallback);
        if (!(value > 0)) {
            throw new IllegalArgumentException("\"" + key + "\" must be more than 0");
        }
        return value;
    }

    private static JsonArray array(JsonObject json, String key) {
        JsonElement value = json.get(key);
        if (value == null || !value.isJsonArray()) {
            throw new IllegalArgumentException("\"" + key + "\" must be a list");
        }
        return value.getAsJsonArray();
    }
}
