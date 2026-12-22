package io.github.salyys1.seasons.dialogexample;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import io.papermc.paper.dialog.Dialog;
import io.papermc.paper.registry.data.dialog.ActionButton;
import io.papermc.paper.registry.data.dialog.DialogBase;
import io.papermc.paper.registry.data.dialog.action.DialogAction;
import io.papermc.paper.registry.data.dialog.body.DialogBody;
import io.papermc.paper.registry.data.dialog.input.DialogInput;
import io.papermc.paper.registry.data.dialog.input.SingleOptionDialogInput;
import io.papermc.paper.registry.data.dialog.type.DialogType;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import net.kyori.adventure.key.Key;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.serializer.gson.GsonComponentSerializer;
import org.bukkit.plugin.Plugin;

/**
 * Opens a page that dialog_kit.py wrote to its paper/ folder. The file holds the dialog and, for every live element,
 * where its text sits in the skinned and in the plain version. Supported: plain_message bodies, all inputs, buttons
 * with a custom click, and the types multi_action, confirmation and notice.
 */
final class SkinnedPage {
    private final JsonObject dialog;
    private final JsonObject live;

    private SkinnedPage(JsonObject file) {
        dialog = file.getAsJsonObject("dialog");
        live = file.getAsJsonObject("live");
    }

    static SkinnedPage load(Plugin plugin, String name) {
        InputStream in = plugin.getResource("pages/" + name + ".json");
        if (in == null) {
            throw new IllegalArgumentException("no page " + name);
        }
        return new SkinnedPage(JsonParser.parseReader(new InputStreamReader(in, StandardCharsets.UTF_8)).getAsJsonObject());
    }

    /** @param values text per live element id; it is inserted as plain text, so player input is safe here */
    Dialog with(Map<String, String> values) {
        JsonObject page = dialog.deepCopy();
        live.entrySet().forEach(entry -> {
            String value = values.getOrDefault(entry.getKey(), "");
            for (JsonElement path : entry.getValue().getAsJsonObject().asMap().values()) {
                find(page, path.getAsString()).addProperty("text", value);
            }
        });
        List<DialogBody> body = new ArrayList<>();
        for (JsonElement part : list(page, "body")) {
            JsonObject message = part.getAsJsonObject();
            if (message.has("contents")) {
                body.add(DialogBody.plainMessage(text(message.get("contents")), message.get("width").getAsInt()));
            }
        }
        List<DialogInput> inputs = new ArrayList<>();
        list(page, "inputs").forEach(part -> inputs.add(input(part.getAsJsonObject())));
        DialogBase base = DialogBase.builder(text(page.get("title"))).externalTitle(text(page.get("external_title")))
            .pause(page.get("pause").getAsBoolean())
            .afterAction(DialogBase.DialogAfterAction.valueOf(page.get("after_action").getAsString().toUpperCase(java.util.Locale.ROOT)))
            .body(body).inputs(inputs).build();
        DialogType type = switch (Key.key(page.get("type").getAsString()).value()) {
            case "confirmation" -> DialogType.confirmation(button(page.get("yes")), button(page.get("no")));
            case "notice" -> DialogType.notice(button(page.get("action")));
            default -> {
                List<ActionButton> buttons = new ArrayList<>();
                list(page, "actions").forEach(b -> buttons.add(button(b)));
                yield DialogType.multiAction(buttons, page.has("exit_action") ? button(page.get("exit_action")) : null, page.get("columns").getAsInt());
            }
        };
        return Dialog.create(factory -> factory.empty().base(base).type(type));
    }

    private static ActionButton button(JsonElement element) {
        JsonObject b = element.getAsJsonObject();
        ActionButton.Builder out = ActionButton.builder(text(b.get("label"))).width(b.get("width").getAsInt());
        if (b.has("tooltip")) {
            out.tooltip(text(b.get("tooltip")));
        }
        if (b.has("action")) {
            JsonObject action = b.getAsJsonObject("action");
            if (!action.has("id")) {
                throw new IllegalArgumentException("plugin pages need {\"custom\": id} clicks, got " + action);
            }
            out.action(DialogAction.customClick(Key.key(action.get("id").getAsString()), null)); // sends all inputs along
        }
        return out.build();
    }

    private static DialogInput input(JsonObject i) {
        String key = i.get("key").getAsString();
        Component label = text(i.get("label"));
        int width = i.has("width") ? i.get("width").getAsInt() : 200;
        boolean shown = !i.has("label_visible") || i.get("label_visible").getAsBoolean();
        return switch (Key.key(i.get("type").getAsString()).value()) {
            case "text" -> DialogInput.text(key, label).width(width).labelVisible(shown)
                .initial(i.has("initial") ? i.get("initial").getAsString() : "").maxLength(i.has("max_length") ? i.get("max_length").getAsInt() : 32).build();
            case "boolean" -> DialogInput.bool(key, label).initial(i.has("initial") && i.get("initial").getAsBoolean()).build();
            case "number_range" -> DialogInput.numberRange(key, label, i.get("start").getAsFloat(), i.get("end").getAsFloat()).width(width)
                .initial(i.has("initial") ? i.get("initial").getAsFloat() : null).step(i.has("step") ? i.get("step").getAsFloat() : null).build();
            case "single_option" -> {
                List<SingleOptionDialogInput.OptionEntry> options = new ArrayList<>();
                for (JsonElement o : i.getAsJsonArray("options")) {
                    JsonObject option = o.getAsJsonObject();
                    options.add(SingleOptionDialogInput.OptionEntry.create(option.get("id").getAsString(), text(option.get("display")),
                        option.has("initial") && option.get("initial").getAsBoolean()));
                }
                yield DialogInput.singleOption(key, label, options).width(width).labelVisible(shown).build();
            }
            default -> throw new IllegalArgumentException("unknown input " + i);
        };
    }

    private static Component text(JsonElement json) {
        return GsonComponentSerializer.gson().deserializeFromTree(json);
    }

    private static JsonArray list(JsonObject object, String key) {
        return object.has(key) ? object.getAsJsonArray(key) : new JsonArray();
    }

    /** Follows a path such as body[0].contents.with[1].extra[3]. */
    private static JsonObject find(JsonElement from, String path) {
        JsonElement at = from;
        for (String step : path.split("\\.")) {
            int bracket = step.indexOf('[');
            at = at.getAsJsonObject().get(bracket < 0 ? step : step.substring(0, bracket));
            if (bracket >= 0) {
                at = at.getAsJsonArray().get(Integer.parseInt(step.substring(bracket + 1, step.length() - 1)));
            }
        }
        return at.getAsJsonObject();
    }
}
