package com.salyvn.mckit.eyes;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.components.AbstractStringWidget;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.navigation.ScreenRectangle;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.network.chat.ClickEvent;
import net.minecraft.network.chat.HoverEvent;
import net.minecraft.network.chat.Style;
import net.minecraft.util.FormattedCharSequence;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.ItemStack;
import org.joml.Vector2f;

/**
 * The words of the picture one by one. A drawn page of a server is one long text of pictures, moves of the pen and words in
 * fonts that sit lower than their line, so the place of a word is only known after the whole text was laid out like the game does it.
 */
final class Words {
    /** A word or a phrase that is written in one go. */
    static final class Word {
        String text;
        float left;
        float top;
        float right;
        float bottom;
        Style style;
        String part;
        int card;

        boolean over(double x, double y) {
            return x >= left && x < right && y >= top && y < bottom;
        }
    }

    /** Everything that one click belongs to: a drawn button with its picture, name and price. */
    private static final class Card {
        final ClickEvent click;
        final List<float[]> boxes = new ArrayList<>();
        final Set<String> words = new LinkedHashSet<>();
        Style style;

        Card(ClickEvent click) {
            this.click = click;
        }

        boolean touches(float[] box) {
            return boxes.stream().anyMatch(one -> box[0] <= one[2] + 3 && box[2] >= one[0] - 3 && box[1] <= one[3] + 3 && box[3] >= one[1] - 3);
        }

        float[] around() {
            float[] all = boxes.getFirst().clone();
            for (float[] box : boxes) {
                all = new float[] {Math.min(all[0], box[0]), Math.min(all[1], box[1]), Math.max(all[2], box[2]), Math.max(all[3], box[3])};
            }
            return all;
        }
    }

    /** All words and cards of one picture. */
    record Page(List<Word> words, List<Card> cards) {
    }

    private Words() {
    }

    /** Lays every text of the picture out again and cuts it where the pen jumps, the height changes or another click begins. Game thread. */
    static Page read(List<Texts.Drawn> lines) {
        Page page = new Page(new ArrayList<>(), new ArrayList<>());
        for (Texts.Drawn line : lines) {
            new Pen(page, line).write();
        }
        for (Word word : page.words) {
            if (word.style.getClickEvent() != null) {
                Card card = cardAt(page, (word.left + word.right) / 2, (word.top + word.bottom) / 2, word.style.getClickEvent());
                if (card != null) {
                    card.words.add(word.text);
                    word.card = page.cards.indexOf(card) + 1;
                }
            }
        }
        return page;
    }

    private static Card cardAt(Page page, double x, double y, ClickEvent click) {
        for (Card card : page.cards) {
            if (click == null || card.click.equals(click)) {
                for (float[] box : card.boxes) {
                    if (x >= box[0] && x < box[2] && y >= box[1] && y < box[3]) {
                        return card;
                    }
                }
            }
        }
        return null;
    }

    /** Writes one text again, letter by letter. */
    private static final class Pen {
        private final Page page;
        private final Texts.Drawn line;
        private final Font font;
        private float x;
        private Word word;
        private boolean space;

        Pen(Page page, Texts.Drawn line) {
            this.page = page;
            this.line = line;
            this.font = line.font();
            this.x = line.x();
        }

        void write() {
            line.line().accept((index, style, c) -> {
                letter(c, style);
                return true;
            });
            finish();
        }

        private void letter(int c, Style style) {
            FormattedCharSequence one = FormattedCharSequence.codepoint(c, style);
            float advance = font.getSplitter().stringWidth(one);
            boolean blank = Character.isWhitespace(c) || Character.isISOControl(c);
            ScreenRectangle drawn = blank ? null : font.prepareText(one, x, line.y(), -1, false, false, 0).bounds();
            float[] box = drawn != null ? box(drawn.left(), drawn.top(), drawn.right(), drawn.bottom()) : advance > 0 ? box(x, line.y(), x + advance, line.y() + 9) : null;
            if (style.getClickEvent() != null && box != null) {
                clickable(style, box);
            }
            if (blank) {
                space = true;
            } else if (!Texts.icon(c)) {
                float[] letter = box != null ? box : box(x, line.y(), x + Math.max(1, advance), line.y() + 8);
                float[] pen = box(x, letter[1], x + Math.max(1, advance), letter[3]);
                if (word == null || !continues(style, pen[0], letter)) {
                    finish();
                    word = new Word();
                    word.text = "";
                    word.style = style;
                    word.part = line.part();
                    word.left = pen[0];
                    word.top = letter[1];
                    word.bottom = letter[3];
                } else if (space) {
                    word.text += " ";
                }
                space = false;
                word.text += Character.toString(c);
                word.right = Math.max(pen[2], pen[0] + 1);
                word.top = Math.min(word.top, letter[1]);
                word.bottom = Math.max(word.bottom, letter[3]);
            }
            x += advance;
        }

        /** A gap wider than a space, a step back, another height or another click begins a new word. */
        private boolean continues(Style style, float left, float[] letter) {
            float gap = left - word.right;
            float blank = font.getSplitter().stringWidth(FormattedCharSequence.codepoint(' ', style)) * line.pose().m00();
            boolean level = style.getFont().equals(word.style.getFont()) || Math.abs(letter[3] - word.bottom) < 3;
            return level && gap > -2 && gap < Math.max(6, blank * 1.6f) && java.util.Objects.equals(style.getClickEvent(), word.style.getClickEvent());
        }

        private void finish() {
            if (word != null && !word.text.isBlank() && page.words.stream().noneMatch(this::same)) {
                page.words.add(word);
            }
            word = null;
            space = false;
        }

        /** Shadows and outlines are the same words again, a pixel beside. */
        private boolean same(Word other) {
            return other.text.equals(word.text) && other.part.equals(word.part) && Math.abs(other.left - word.left) < 2.5 && Math.abs(other.top - word.top) < 2.5;
        }

        private float[] box(float left, float top, float right, float bottom) {
            Vector2f a = line.pose().transformPosition(new Vector2f(left, top));
            Vector2f b = line.pose().transformPosition(new Vector2f(right, bottom));
            return new float[] {a.x, a.y, b.x, b.y};
        }

        private void clickable(Style style, float[] box) {
            Card mine = null;
            for (Card card : List.copyOf(page.cards)) {
                if (card.click.equals(style.getClickEvent()) && card.touches(box)) {
                    if (mine == null) {
                        mine = card;
                        card.boxes.add(box);
                    } else {                                    // this piece joins two that were apart until now
                        mine.boxes.addAll(card.boxes);
                        page.cards.remove(card);
                    }
                }
            }
            if (mine == null) {
                mine = new Card(style.getClickEvent());
                mine.boxes.add(box);
                page.cards.add(mine);
            }
            if (mine.style == null || style.getHoverEvent() != null) {
                mine.style = style;
            }
        }
    }

    // ------------------------------------------------------------ the commands
    static JsonObject words(boolean everything) throws Exception {
        List<Texts.Drawn> lines = Texts.onScreen();
        return Eyes.call(() -> {
            Page page = read(lines);
            boolean window = Port.screen() != null && !everything;
            JsonArray words = new JsonArray();
            JsonArray cards = new JsonArray();
            for (Word word : page.words) {
                if (window && word.part.equals("hud")) {
                    continue;                                   // behind the open window
                }
                List<String> told = tooltip(word.style);
                words.add(Json.of("text", word.text, "x", Math.round((word.left + word.right) / 2), "y", Math.round((word.top + word.bottom) / 2), "width", Math.round(word.right - word.left),
                    "height", Math.round(word.bottom - word.top), "click", word.style.getClickEvent() != null ? true : null, "tooltip", told.isEmpty() ? null : String.join("\n", told),
                    "card", word.card > 0 ? word.card : null, "part", word.part));
            }
            for (int i = 0; i < page.cards.size(); i++) {
                Card card = page.cards.get(i);
                float[] all = card.around();
                List<String> told = tooltip(card.style);
                cards.add(Json.of("card", i + 1, "words", card.words, "x", Math.round((all[0] + all[2]) / 2), "y", Math.round((all[1] + all[3]) / 2), "width", Math.round(all[2] - all[0]),
                    "height", Math.round(all[3] - all[1]), "does", does(card.click), "tooltip", told.isEmpty() ? null : String.join("\n", told)));
            }
            return Json.of("screen", Look.screenName(), "words", words, "cards", cards.isEmpty() ? null : cards);
        });
    }

    /** What kind of thing a click does, not which command: a player does not see that either. */
    private static String does(ClickEvent click) {
        return click.action().getSerializedName().replace('_', ' ');
    }

    static List<String> tooltip(Style style) {
        return switch (style.getHoverEvent()) {
            case HoverEvent.ShowText text -> Texts.lines(text.value());
            case HoverEvent.ShowItem item -> itemWords(Port.stack(item));
            case null, default -> List.of();
        };
    }

    private static List<String> tooltip(AbstractWidget widget) {
        var tooltip = widget.tooltip.get();
        return tooltip == null ? null : tooltip.toCharSequence(Minecraft.getInstance()).stream().map(Texts::plain).filter(line -> !line.isEmpty()).toList();
    }

    static List<String> itemWords(ItemStack stack) {
        List<String> out = new ArrayList<>();
        Screen.getTooltipFromItem(Minecraft.getInstance(), stack).forEach(line -> out.addAll(Texts.lines(line)));
        return out;
    }

    /** The thing under the mouse as a player sees it there: its words, its tooltip, and what is in his own bag. */
    static JsonObject pointer() throws Exception {
        List<Texts.Drawn> lines = Eyes.call(() -> Port.screen() != null) ? Texts.onScreen() : List.of();
        return Eyes.call(() -> {
            Minecraft game = Look.game();
            double x = game.mouseHandler.xpos * game.getWindow().getGuiScaledWidth() / game.getWindow().getScreenWidth();
            double y = game.mouseHandler.ypos * game.getWindow().getGuiScaledHeight() / game.getWindow().getScreenHeight();
            JsonObject out = Json.of("x", x, "y", y, "screen", Look.screenName());
            under(out, read(lines), x, y);
            JsonArray bag = bag();
            return Json.put(out, "bag", bag);
        });
    }

    static JsonArray bag() {
        JsonArray bag = new JsonArray();
        if (Look.game().player != null) {
            Inventory own = Look.game().player.getInventory();
            for (int i = 0; i < own.getContainerSize(); i++) {
                ItemStack stack = own.getItem(i);
                if (!stack.isEmpty()) {
                    bag.add(Json.put(Look.item(stack), "place", i < 9 ? "hotbar " + (i + 1) : i < 36 ? "bag" : "worn"));
                }
            }
        }
        return bag;
    }

    /** Slot, control or word at a point of the open window. */
    static void under(JsonObject out, Page page, double x, double y) {
        Screen screen = Port.screen();
        if (screen instanceof AbstractContainerScreen<?> container) {
            for (Slot slot : container.getMenu().slots) {
                double left = container.leftPos + slot.x;
                double top = container.topPos + slot.y;
                if (slot.isActive() && x >= left - 1 && x < left + 17 && y >= top - 1 && y < top + 17) {
                    Json.put(out, "over", "slot", "slot", slot.index, "item", Look.item(slot.getItem()), "text", slot.hasItem() ? Texts.plain(slot.getItem().getHoverName()) : null,
                        "tooltip", slot.hasItem() ? itemWords(slot.getItem()) : null, "at_x", left + 8, "at_y", top + 8);
                    return;
                }
            }
        }
        if (screen == null) {
            Json.put(out, "over", "nothing");
            return;
        }
        Word near = null;
        for (Word word : page.words) {
            if (word.over(x, y) && !word.part.equals("hud")) {
                near = word;                                    // the last one lies on top
            }
        }
        Card card = cardAt(page, x, y, null);
        AbstractWidget[] control = {null};
        Look.widgets(screen, widget -> {
            if (widget.visible && !(widget instanceof AbstractStringWidget) && widget.isMouseOver(x, y) && widget.getMessage() != null && !Texts.clean(widget.getMessage().getString()).isEmpty()) {
                control[0] = widget;
            }
        });
        if (card != null) {
            float[] all = card.around();
            Json.put(out, "over", "word", "text", near != null ? near.text : String.join(" ", card.words), "card", card.words, "tooltip", tooltip(card.style), "click", true,
                "at_x", Math.round((all[0] + all[2]) / 2), "at_y", Math.round((all[1] + all[3]) / 2));
        } else if (control[0] != null) {
            AbstractWidget widget = control[0];
            Json.put(out, "over", "control", "text", Texts.plain(widget.getMessage()), "value", Look.value(widget), "active", widget.active, "tooltip", tooltip(widget),
                "at_x", widget.getX() + widget.getWidth() / 2, "at_y", widget.getY() + widget.getHeight() / 2);
        } else if (near != null) {
            Json.put(out, "over", "word", "text", near.text, "tooltip", tooltip(near.style), "at_x", Math.round((near.left + near.right) / 2), "at_y", Math.round((near.top + near.bottom) / 2));
        } else {
            Json.put(out, "over", "nothing");
        }
    }
}
