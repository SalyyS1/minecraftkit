package com.salyvn.mckit.eyes;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonNull;
import com.google.gson.JsonObject;
import com.google.gson.JsonPrimitive;
import java.util.ArrayList;
import java.util.List;

/** Short ways to write and read JSON. A null value leaves its key out, so answers stay short. */
final class Json {
    private Json() {
    }

    static JsonObject of(Object... pairs) {
        return put(new JsonObject(), pairs);
    }

    static JsonObject put(JsonObject object, Object... pairs) {
        for (int i = 0; i < pairs.length; i += 2) {
            JsonElement value = element(pairs[i + 1]);
            if (value != null) {
                object.add((String) pairs[i], value);
            }
        }
        return object;
    }

    static JsonArray list(Iterable<?> values) {
        JsonArray array = new JsonArray();
        for (Object value : values) {
            JsonElement element = element(value);
            array.add(element == null ? JsonNull.INSTANCE : element);
        }
        return array;
    }

    private static JsonElement element(Object value) {
        return switch (value) {
            case null -> null;
            case JsonElement element -> element;
            case Boolean flag -> new JsonPrimitive(flag);
            case Double number -> new JsonPrimitive(Double.isFinite(number) ? Math.round(number * 1000) / 1000.0 : 0.0);
            case Float number -> new JsonPrimitive(Float.isFinite(number) ? Math.round(number * 1000.0) / 1000.0 : 0.0);
            case Number number -> new JsonPrimitive(number);
            case java.util.Collection<?> many -> list(many);       // not Iterable: a Path is one too, of itself
            default -> new JsonPrimitive(value.toString());
        };
    }

    static String text(JsonObject object, String key, String otherwise) {
        JsonElement value = object.get(key);
        return value == null || !value.isJsonPrimitive() ? otherwise : value.getAsString();
    }

    static double number(JsonObject object, String key, double otherwise) throws Eyes.Refused {
        JsonElement value = object.get(key);
        if (value == null || value.isJsonNull()) {
            return otherwise;
        }
        try {
            double number = value.getAsDouble();
            if (Double.isFinite(number)) {
                return number;
            }
        } catch (RuntimeException notANumber) {
            // the sentence below says it
        }
        throw new Eyes.Refused(key + " must be a number, not " + value);
    }

    static boolean flag(JsonObject object, String key, boolean otherwise) {
        JsonElement value = object.get(key);
        return value == null || !value.isJsonPrimitive() ? otherwise : value.getAsBoolean();
    }

    /** Words from "a, b c" or ["a", "b"]; empty when the key is missing. */
    static List<String> words(JsonObject object, String key) {
        JsonElement value = object.get(key);
        List<String> out = new ArrayList<>();
        if (value != null && value.isJsonArray()) {
            value.getAsJsonArray().forEach(one -> out.add(one.getAsString()));
        } else if (value != null && value.isJsonPrimitive()) {
            for (String word : value.getAsString().trim().split("[\\s,]+")) {
                if (!word.isEmpty()) {
                    out.add(word);
                }
            }
        }
        return out;
    }

    /** Numbers from "1 2 3" or [1, 2, 3]; null when the key is missing. */
    static double[] numbers(JsonObject object, String key, int least) throws Eyes.Refused {
        JsonElement value = object.get(key);
        if (value == null || value.isJsonNull()) {
            return null;
        }
        String[] parts = (value.isJsonArray() ? value.getAsJsonArray().toString().replaceAll("[\\[\\]\"]", "") : value.getAsString()).trim().split("[\\s,]+");
        double[] numbers = new double[parts.length];
        try {
            for (int i = 0; i < parts.length; i++) {
                numbers[i] = Double.parseDouble(parts[i]);
            }
        } catch (NumberFormatException error) {
            throw new Eyes.Refused(key + " must be numbers, not " + value);
        }
        if (numbers.length < least) {
            throw new Eyes.Refused(key + " needs " + least + " numbers");
        }
        return numbers;
    }
}
