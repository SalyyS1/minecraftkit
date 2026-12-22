package com.salyvn.mckit.eyes;

import com.google.gson.JsonObject;
import com.mojang.blaze3d.platform.InputConstants;
import com.mojang.blaze3d.platform.Window;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.components.AbstractScrollArea;
import net.minecraft.client.gui.components.AbstractStringWidget;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.components.MultiLineEditBox;
import net.minecraft.client.gui.components.events.ContainerEventHandler;
import net.minecraft.client.gui.components.events.GuiEventListener;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.client.input.CharacterEvent;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonInfo;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.component.DataComponents;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.phys.Vec3;

/** Mouse and keyboard, through the same methods of the game that the real ones use. Methods run on command threads. */
final class Hands {
    private static final int PRESS = 1;
    private static final int RELEASE = 0;
    private static final Map<String, String> KEYS = Map.ofEntries(Map.entry("esc", "escape"), Map.entry("return", "enter"), Map.entry("shift", "left.shift"),
        Map.entry("ctrl", "left.control"), Map.entry("alt", "left.alt"), Map.entry("up", "up"), Map.entry("pageup", "page.up"), Map.entry("pagedown", "page.down"),
        Map.entry("/", "slash"), Map.entry(".", "period"), Map.entry(",", "comma"), Map.entry("-", "minus"), Map.entry("=", "equal"));
    private static long lastClick;

    record Spot(double x, double y, String kind, String text) {
    }

    private static final class SwitchedOff extends Exception {
        SwitchedOff(String message) {
            super(message);
        }
    }

    private Hands() {
    }

    // ------------------------------------------------------------ screens
    static JsonObject click(JsonObject args) throws Exception {
        String words = Json.text(args, "text", null);
        double[] at = Json.numbers(args, "at", 2);
        int nth = (int) Json.number(args, "nth", 1);
        int slot = (int) Json.number(args, "slot", -1);
        Spot spot = null;
        if (at != null) {
            spot = new Spot(at[0], at[1], "point", null);
        } else if (slot >= 0) {
            spot = Eyes.call(() -> slot(slot));
        } else if (words != null) {
            for (int left = 40; spot == null && left >= 0; left--) {    // "Respawn" and others switch on a moment after they appear
                try {
                    spot = Eyes.call(() -> find(words, nth));
                    break;
                } catch (SwitchedOff notYet) {
                    if (left == 0) {
                        throw new Eyes.Refused(notYet.getMessage());
                    }
                    Eyes.waitTicks(1);
                }
            }
            if (spot == null) {
                spot = drawn(words, nth);
            }
        } else {
            throw new Eyes.Refused("click what? Give a text, a slot or a point");
        }
        if (spot == null) {
            throw new Eyes.Refused("nothing to click with the text \"" + words + "\". " + Eyes.call(Look::where));
        }
        int button = switch (Json.text(args, "button", "left")) {
            case "right" -> 1;
            case "middle" -> 2;
            default -> 0;
        };
        press(spot, button, Json.flag(args, "shift", false), Json.flag(args, "double", false));
        Eyes.waitTicks(2);
        return Json.of("clicked", spot.text(), "kind", spot.kind(), "x", spot.x(), "y", spot.y(), "screen", Eyes.call(Look::screenName));
    }

    private static Spot slot(int number) throws Eyes.Refused {
        if (!(Look.game().screen instanceof AbstractContainerScreen<?> container)) {
            throw new Eyes.Refused("no container is open. " + Look.where());
        }
        if (number >= container.getMenu().slots.size()) {
            throw new Eyes.Refused("this container has the slots 0 to " + (container.getMenu().slots.size() - 1));
        }
        return spot(container, container.getMenu().slots.get(number));
    }

    private static Spot spot(AbstractContainerScreen<?> container, Slot slot) {
        return new Spot(container.leftPos + slot.x + 8, container.topPos + slot.y + 8, "slot " + slot.index, slot.hasItem() ? Texts.plain(slot.getItem().getHoverName()) : "empty");
    }

    /** Controls first, then items by name, then items by lore. An exact text wins over a text that only contains the words. */
    private static Spot find(String words, int nth) throws Eyes.Refused, SwitchedOff {
        Screen screen = Look.game().screen;
        if (screen == null) {
            throw new Eyes.Refused("no screen is open, so there is nothing to click. Use `use` or `attack` for the world");
        }
        List<AbstractWidget> exact = new ArrayList<>();
        List<AbstractWidget> loose = new ArrayList<>();
        Look.widgets(screen, widget -> {
            if (widget.visible && !(widget instanceof AbstractStringWidget) && widget.getMessage() != null) {
                String text = widget.getMessage().getString();
                if (Texts.fold(text).equals(Texts.fold(words))) {
                    exact.add(widget);
                } else if (Texts.contains(text, words)) {
                    loose.add(widget);
                }
            }
        });
        exact.addAll(loose);
        if (exact.size() >= nth) {
            AbstractWidget widget = exact.get(nth - 1);
            if (!widget.active) {
                throw new SwitchedOff("\"" + Texts.plain(widget.getMessage()) + "\" is there but switched off");
            }
            reveal(screen, widget);
            return new Spot(widget.getX() + widget.getWidth() / 2.0, widget.getY() + widget.getHeight() / 2.0, "control", Texts.plain(widget.getMessage()));
        }
        if (screen instanceof AbstractContainerScreen<?> container) {
            List<Slot> same = new ArrayList<>();
            List<Slot> named = new ArrayList<>();
            List<Slot> told = new ArrayList<>();
            for (Slot slot : container.getMenu().slots) {
                if (slot.hasItem()) {
                    String name = slot.getItem().getHoverName().getString();
                    var lore = slot.getItem().get(DataComponents.LORE);
                    if (Texts.fold(name).equals(Texts.fold(words))) {
                        same.add(slot);
                    } else if (Texts.contains(name, words)) {
                        named.add(slot);
                    } else if (lore != null && lore.lines().stream().anyMatch(line -> Texts.contains(line.getString(), words))) {
                        told.add(slot);
                    }
                }
            }
            same.addAll(named);
            same.addAll(told);
            if (same.size() >= nth) {
                return spot(container, same.get(nth - 1));
            }
        }
        return null;
    }

    /** Text with a link: in a dialog, a book or the chat. */
    private static Spot drawn(String words, int nth) throws Exception {
        int left = nth;
        for (Texts.Drawn line : Texts.onScreen()) {
            float[] at = Texts.find(line, words);
            if (at != null && --left == 0) {
                return new Spot(at[0], at[1], "text", line.text());
            }
        }
        return null;
    }

    /** Scrolls every area around the control so far that its middle can be clicked. */
    private static boolean reveal(ContainerEventHandler parent, AbstractWidget wanted) {
        for (GuiEventListener child : parent.children()) {
            if (child == wanted) {
                return true;
            }
            if (child instanceof ContainerEventHandler inner && reveal(inner, wanted)) {
                if (inner instanceof AbstractScrollArea area) {
                    int middle = wanted.getY() + wanted.getHeight() / 2;
                    if (middle < area.getY() + 4 || middle > area.getBottom() - 4) {
                        area.setScrollAmount(area.scrollAmount() + middle - (area.getY() + area.getHeight() / 2.0));
                    }
                }
                return true;
            }
        }
        return false;
    }

    private static void moveTo(double x, double y) {
        Minecraft game = Look.game();
        Window window = game.getWindow();
        game.mouseHandler.xpos = x * window.getScreenWidth() / window.getGuiScaledWidth();
        game.mouseHandler.ypos = y * window.getScreenHeight() / window.getGuiScaledHeight();
        if (game.screen != null) {
            game.screen.mouseMoved(x, y);
        }
    }

    private static void press(Spot spot, int button, boolean shift, boolean twice) throws Exception {
        long rest = 300 - (System.currentTimeMillis() - lastClick);
        if (rest > 0) {
            Thread.sleep(rest);                                 // two quick clicks would be one double click, which collects items
        }
        Eyes.call(() -> {
            moveTo(spot.x(), spot.y());
            return null;
        });
        Eyes.waitPictures(1);                                   // some parts react to the mouse only after they were drawn under it
        Journal.action();
        for (int i = 0; i < (twice ? 2 : 1); i++) {
            mouse(button, PRESS, shift);
            Eyes.waitTicks(1);
            mouse(button, RELEASE, shift);
        }
        lastClick = System.currentTimeMillis();
    }

    private static void mouse(int button, int action, boolean shift) throws Exception {
        Eyes.call(() -> {
            Minecraft game = Look.game();
            game.mouseHandler.onButton(game.getWindow().handle(), new MouseButtonInfo(button, shift ? 1 : 0), action);
            return null;
        });
    }

    static JsonObject hover(JsonObject args) throws Exception {
        String words = Json.text(args, "text", null);
        int slot = (int) Json.number(args, "slot", -1);
        double[] at = Json.numbers(args, "at", 2);
        Spot spot = at != null ? new Spot(at[0], at[1], "point", null) : slot >= 0 ? Eyes.call(() -> slot(slot)) : words == null ? null : Eyes.call(() -> find(words, 1));
        if (spot == null) {
            throw new Eyes.Refused("nothing to point at. " + Eyes.call(Look::where));
        }
        Eyes.call(() -> {
            moveTo(spot.x(), spot.y());
            return null;
        });
        Eyes.waitPictures(1);
        return Json.of("over", spot.text(), "kind", spot.kind(), "x", spot.x(), "y", spot.y());
    }

    static JsonObject scroll(JsonObject args) throws Exception {
        double[] at = Json.numbers(args, "at", 2);
        double amount = Json.number(args, "amount", -1);
        Eyes.call(() -> {
            Minecraft game = Look.game();
            if (at != null) {
                moveTo(at[0], at[1]);
            } else if (game.screen != null) {
                moveTo(game.getWindow().getGuiScaledWidth() / 2.0, game.getWindow().getGuiScaledHeight() / 2.0);
            }
            for (int i = 0; i < Math.min(100, Math.abs(amount)); i++) {
                game.mouseHandler.onScroll(game.getWindow().handle(), 0, Math.signum(amount));
            }
            return null;
        });
        return Json.of("scrolled", amount);
    }

    static JsonObject type(JsonObject args) throws Exception {
        String text = Json.text(args, "text", "");
        String field = Json.text(args, "field", null);
        JsonObject out = Eyes.call(() -> {
            Minecraft game = Look.game();
            Screen screen = game.screen;
            if (screen == null) {
                throw new Eyes.Refused("no screen is open to type into. For a message use `chat`, for a command `command`");
            }
            List<AbstractWidget> fields = new ArrayList<>();
            Look.widgets(screen, widget -> {
                if ((widget instanceof EditBox || widget instanceof MultiLineEditBox) && widget.visible && widget.active) {
                    fields.add(widget);
                }
            });
            AbstractWidget chosen = null;
            for (int i = 0; i < fields.size() && chosen == null; i++) {
                AbstractWidget one = fields.get(i);
                if (field == null ? one.isFocused() : field.equals(String.valueOf(i + 1)) || Texts.contains(one.getMessage().getString(), field)) {
                    chosen = one;
                }
            }
            if (field != null && chosen == null) {
                throw new Eyes.Refused("no text field \"" + field + "\"; there are " + fields.size() + ": " + fields.stream().map(one -> Texts.plain(one.getMessage())).toList());
            }
            if (chosen == null && !fields.isEmpty()) {
                chosen = fields.getFirst();
            }
            if (chosen != null) {
                focus(screen, chosen);
                if (Json.flag(args, "clear", false)) {
                    if (chosen instanceof EditBox box) {
                        box.setValue("");
                    } else {
                        ((MultiLineEditBox) chosen).setValue("");
                    }
                }
            }
            long window = game.getWindow().handle();
            text.codePoints().forEach(c -> {
                if (c == '\n') {
                    game.keyboardHandler.keyPress(window, PRESS, new KeyEvent(InputConstants.KEY_RETURN, 0, 0));
                } else {
                    game.keyboardHandler.charTyped(window, new CharacterEvent(c, 0));
                }
            });
            return Json.of("field", chosen == null ? null : Texts.plain(chosen.getMessage()), "value", chosen == null ? null : Look.value(chosen));
        });
        if (Json.flag(args, "enter", false)) {
            key(Json.of("key", "enter"));
        }
        return out;
    }

    private static boolean focus(ContainerEventHandler parent, AbstractWidget wanted) {
        for (GuiEventListener child : parent.children()) {
            if (child == wanted || child instanceof ContainerEventHandler inner && focus(inner, wanted)) {
                parent.setFocused(child);
                return true;
            }
        }
        return false;
    }

    static JsonObject key(JsonObject args) throws Exception {
        String name = Json.text(args, "key", "").toLowerCase(Locale.ROOT);
        double seconds = Math.min(60, Json.number(args, "seconds", 0));
        InputConstants.Key key = Eyes.call(() -> {
            KeyMapping mapping = KeyMapping.get(name.startsWith("key.") ? name : "key." + name);        // a name of the controls: drop, inventory, chat
            if (mapping != null && !mapping.isUnbound() && name.length() > 1) {
                return mapping.key;
            }
            String asked = KEYS.getOrDefault(name, name);
            for (String full : new String[] {name, "key.keyboard." + asked, "key.mouse." + asked}) {
                try {
                    return InputConstants.getKey(full);
                } catch (IllegalArgumentException next) {
                    // the next way to write it
                }
            }
            throw new Eyes.Refused("no key \"" + name + "\". Use letters, f1 to f12, esc, enter, tab, space, shift, up, down, or a name like inventory, drop, swapOffhand");
        });
        int modifiers = (Json.flag(args, "shift", false) ? 1 : 0) | (Json.flag(args, "ctrl", false) ? 2 : 0) | (Json.flag(args, "alt", false) ? 4 : 0);
        Journal.action();
        keyboard(key, PRESS, modifiers);
        if (seconds > 0) {
            Eyes.waitTicks((int) Math.ceil(seconds * 20));
        } else {
            Eyes.waitTicks(1);
        }
        keyboard(key, RELEASE, modifiers);
        Eyes.waitTicks(1);
        return Json.of("key", key.getName(), "screen", Eyes.call(Look::screenName));
    }

    private static void keyboard(InputConstants.Key key, int action, int modifiers) throws Exception {
        Eyes.call(() -> {
            Minecraft game = Look.game();
            if (key.getType() == InputConstants.Type.MOUSE) {
                game.mouseHandler.onButton(game.getWindow().handle(), new MouseButtonInfo(key.getValue(), modifiers), action);
            } else {
                game.keyboardHandler.keyPress(game.getWindow().handle(), action, new KeyEvent(key.getValue(), 0, modifiers));
            }
            return null;
        });
    }

    static JsonObject close() throws Exception {
        return Eyes.call(() -> {
            Minecraft game = Look.game();
            String before = Look.screenName();
            if (game.screen instanceof AbstractContainerScreen<?>) {
                game.player.closeContainer();
            } else if (game.screen != null && game.level != null) {
                game.setScreen(null);
            }
            return Json.of("closed", before);
        });
    }

    // ------------------------------------------------------------ the world
    /** Turns to a point, an entity or an angle. Returns what is under the crosshair afterwards. */
    static JsonObject lookAt(JsonObject args) throws Exception {
        double[] at = Json.numbers(args, "at", 2);
        String name = Json.text(args, "entity", null);
        Eyes.call(() -> {
            LocalPlayer me = Look.player();
            if (name != null) {
                List<Entity> found = Look.near(64, name);
                if (found.isEmpty()) {
                    throw new Eyes.Refused("no entity \"" + name + "\" within 64 blocks");
                }
                face(me, found.getFirst().getBoundingBox().getCenter());
            } else if (at == null) {
                throw new Eyes.Refused("look where? Give x y z, or yaw pitch, or an entity");
            } else if (at.length == 2) {
                turn(me, (float) at[0], (float) at[1]);
            } else {
                boolean block = at[0] == Math.rint(at[0]) && at[1] == Math.rint(at[1]) && at[2] == Math.rint(at[2]);
                face(me, block ? new Vec3(at[0] + .5, at[1] + .5, at[2] + .5) : new Vec3(at[0], at[1], at[2]));
            }
            return null;
        });
        Eyes.waitTicks(2);
        return Eyes.call(() -> Json.of("yaw", Mth.wrapDegrees(Look.player().getYRot()), "pitch", Look.player().getXRot(), "looking_at", Look.target()));
    }

    static void face(LocalPlayer me, Vec3 point) {
        Vec3 way = point.subtract(me.getEyePosition());
        turn(me, (float) Math.toDegrees(Math.atan2(-way.x, way.z)), (float) -Math.toDegrees(Math.atan2(way.y, Math.hypot(way.x, way.z))));
    }

    static void turn(LocalPlayer me, float yaw, float pitch) {
        me.setYRot(me.getYRot() + Mth.wrapDegrees(yaw - me.getYRot()));
        me.setXRot(Mth.clamp(pitch, -90, 90));
        me.yRotO = me.getYRot();
        me.xRotO = me.getXRot();
    }

    /** Left or right mouse button in the world, for one click or for some seconds. */
    static JsonObject worldClick(JsonObject args, boolean attack) throws Exception {
        if (args.has("at") || args.has("entity")) {
            lookAt(args);
        }
        double seconds = Math.min(60, Json.number(args, "seconds", 0));
        JsonObject target = Eyes.call(() -> {
            Look.player();
            if (Look.game().screen != null) {
                throw new Eyes.Refused("a screen covers the world. " + Look.where());
            }
            JsonObject seen = Look.target();
            double[] at = Json.numbers(args, "at", 2);
            if (at != null && at.length > 2 && (seen == null || !seen.has("block") || seen.get("x").getAsInt() != Mth.floor(at[0]) || seen.get("y").getAsInt() != Mth.floor(at[1]) || seen.get("z").getAsInt() != Mth.floor(at[2]))) {
                throw new Eyes.Refused("the crosshair does not reach that block: " + (seen == null ? "it is too far away, or nothing is there" : "in the way is " + seen));
            }
            if (args.has("entity") && (seen == null || !seen.has("entity") || !Look.matches(Look.game().crosshairPickEntity, Json.text(args, "entity", "")))) {
                throw new Eyes.Refused("the crosshair does not reach \"" + Json.text(args, "entity", "") + "\": " + (seen == null ? "too far away, or nothing to click (displays need an interaction entity)" : "in front is " + seen));
            }
            return seen;
        });
        Journal.action();
        KeyMapping key = attack ? Look.game().options.keyAttack : Look.game().options.keyUse;
        boolean grabbed = Eyes.call(() -> {
            boolean before = Look.game().mouseHandler.mouseGrabbed;
            Look.game().mouseHandler.mouseGrabbed = true;       // the game digs only with a caught mouse; an unwatched window has none
            Look.game().missTime = 0;
            key.setDown(true);
            KeyMapping.click(key.key);
            return before;
        });
        Eyes.waitTicks(Math.max(1, (int) Math.ceil(seconds * 20)));
        Eyes.call(() -> {
            key.setDown(false);
            Look.game().mouseHandler.mouseGrabbed = grabbed && Look.game().screen == null;
            return null;
        });
        Eyes.waitTicks(2);
        return Json.of(attack ? "attacked" : "used", target == null ? "the air" : target, "screen", Eyes.call(Look::screenName));
    }

    static JsonObject select(JsonObject args) throws Exception {
        int slot = (int) Json.number(args, "slot", 1);
        if (slot < 1 || slot > 9) {
            throw new Eyes.Refused("the hotbar has the slots 1 to 9");
        }
        JsonObject held = Eyes.call(() -> {
            Look.player().getInventory().setSelectedSlot(slot - 1);
            return Look.item(Look.player().getMainHandItem());
        });
        Eyes.waitTicks(1);
        return Json.of("slot", slot, "held", held);
    }
}
