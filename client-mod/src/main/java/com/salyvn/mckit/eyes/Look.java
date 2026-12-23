package com.salyvn.mckit.eyes;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.function.Consumer;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.components.AbstractButton;
import net.minecraft.client.gui.components.AbstractSelectionList;
import net.minecraft.client.gui.components.AbstractSliderButton;
import net.minecraft.client.gui.components.AbstractStringWidget;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.components.Checkbox;
import net.minecraft.client.gui.components.CycleButton;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.components.ItemDisplayWidget;
import net.minecraft.client.gui.components.MultiLineEditBox;
import net.minecraft.client.gui.components.PlayerTabOverlay;
import net.minecraft.client.gui.components.events.ContainerEventHandler;
import net.minecraft.client.gui.components.events.GuiEventListener;
import net.minecraft.client.gui.screens.ChatScreen;
import net.minecraft.client.gui.screens.ConfirmScreen;
import net.minecraft.client.gui.screens.ConnectScreen;
import net.minecraft.client.gui.screens.DeathScreen;
import net.minecraft.client.gui.screens.DisconnectedScreen;
import net.minecraft.client.gui.screens.PauseScreen;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.gui.screens.dialog.DialogScreen;
import net.minecraft.client.gui.screens.dialog.WaitingForResponseScreen;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.client.gui.screens.inventory.AbstractSignEditScreen;
import net.minecraft.client.gui.screens.inventory.BookViewScreen;
import net.minecraft.client.gui.screens.inventory.CreativeModeInventoryScreen;
import net.minecraft.client.gui.screens.inventory.InventoryScreen;
import net.minecraft.client.multiplayer.ServerData;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.server.permissions.LevelBasedPermissionSet;
import net.minecraft.world.entity.Display;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.component.CustomModelData;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.EntityHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.scores.DisplaySlot;
import net.minecraft.world.scores.Objective;
import net.minecraft.world.scores.PlayerScoreEntry;
import net.minecraft.world.scores.PlayerTeam;
import net.minecraft.world.scores.Scoreboard;

/** Reads what the player has in front of him. Everything here runs on the game thread. */
final class Look {
    private Look() {
    }

    static Minecraft game() {
        return Minecraft.getInstance();
    }

    static LocalPlayer player() throws Eyes.Refused {
        LocalPlayer player = game().player;
        if (player == null || game().level == null) {
            throw new Eyes.Refused("not on a server. " + where());
        }
        return player;
    }

    /** One sentence about the open screen, for error messages. */
    static String where() {
        Screen screen = Port.screen();
        if (screen == null) {
            return game().level == null ? "The client is between two screens." : "No screen is open.";
        }
        List<String> words = new ArrayList<>();
        widgets(screen, widget -> {
            String text = Texts.plain(widget.getMessage());
            if (widget.visible && text != null && !text.isEmpty() && words.size() < 12) {
                words.add(widget instanceof AbstractStringWidget ? text : "[" + text + "]");
            }
        });
        return "Open screen: " + kind(screen) + " \"" + Texts.plain(screen.getTitle()) + "\" " + String.join(" ", words);
    }

    // ------------------------------------------------------------ state
    static JsonObject state(JsonObject args) {
        Minecraft game = game();
        JsonObject out = new JsonObject();
        ServerData server = game.getCurrentServer();
        Json.put(out, "in_world", game.level != null && game.player != null, "server", server == null ? null : server.ip, "screen", screenName());
        if (game.player != null && game.level != null) {
            LocalPlayer me = game.player;
            Json.put(out, "player", me.getGameProfile().name(), "gamemode", game.gameMode.getPlayerMode().getName(),
                "world", game.level.dimension().identifier(), "x", me.getX(), "y", me.getY(), "z", me.getZ(),
                "yaw", net.minecraft.util.Mth.wrapDegrees(me.getYRot()), "pitch", me.getXRot(), "on_ground", me.onGround(),
                "health", me.getHealth(), "max_health", me.getMaxHealth(), "food", me.getFoodData().getFoodLevel(), "level", me.experienceLevel,
                "slot", me.getInventory().getSelectedSlot() + 1, "held", item(me.getMainHandItem()), "offhand", item(me.getOffhandItem()),
                "looking_at", target(), "time", Port.timeOfDay(), "in_water", me.isInWater(), "under_water", me.isUnderWater(),
                "permission", me.permissions() instanceof LevelBasedPermissionSet rights ? rights.level().id() : 0, "bag", Json.flag(args, "bag", false) ? Words.bag() : null);
            Json.put(out, "scoreboard", sidebar(), "bossbars", bossbars(), "tab", tab());
            Json.put(out, "title", Texts.plain(Port.title()), "subtitle", Texts.plain(Port.subtitle()), "actionbar", Texts.plain(Port.actionBar()));
        }
        Json.put(out, "messages", Journal.messages((int) (args.has("last") ? args.get("last").getAsDouble() : 0), Json.flag(args, "keep", false)));
        return out;
    }

    static String screenName() {
        Screen screen = Port.screen();
        return screen == null ? null : kind(screen) + ": " + Texts.plain(screen.getTitle());
    }

    static JsonObject target() {
        HitResult hit = game().hitResult;
        if (hit instanceof EntityHitResult entity) {
            return Json.of("entity", entity(entity.getEntity()));
        }
        if (hit instanceof BlockHitResult block && hit.getType() == HitResult.Type.BLOCK) {
            var at = block.getBlockPos();
            return Json.of("block", BuiltInRegistries.BLOCK.getKey(game().level.getBlockState(at).getBlock()), "x", at.getX(), "y", at.getY(), "z", at.getZ(), "side", block.getDirection().getName());
        }
        return null;
    }

    /** The lines of the list at the side, or none. */
    static List<String> sidebarLines() {
        JsonObject side = sidebar();
        List<String> out = new ArrayList<>();
        if (side != null) {
            side.getAsJsonArray("lines").forEach(line -> out.add(line.getAsString()));
        }
        return out;
    }

    private static JsonObject sidebar() {
        Scoreboard board = game().level.getScoreboard();
        PlayerTeam mine = board.getPlayersTeam(game().player.getScoreboardName());
        DisplaySlot own = mine == null ? null : Port.sideOf(mine);
        Objective objective = own == null ? null : board.getDisplayObjective(own);
        objective = objective == null ? board.getDisplayObjective(DisplaySlot.SIDEBAR) : objective;
        if (objective == null) {
            return null;
        }
        var format = objective.numberFormatOrDefault(net.minecraft.network.chat.numbers.StyledFormat.SIDEBAR_DEFAULT);
        List<String> lines = board.listPlayerScores(objective).stream().filter(entry -> !entry.isHidden())
            .sorted(Comparator.comparing(PlayerScoreEntry::value).reversed().thenComparing(PlayerScoreEntry::owner, String.CASE_INSENSITIVE_ORDER)).limit(15)
            .map(entry -> (Texts.plain(PlayerTeam.formatNameForTeam(board.getPlayersTeam(entry.owner()), entry.ownerName())) + "  " + Texts.plain(entry.formatValue(format))).strip()).toList();
        return Json.of("title", Texts.plain(objective.getDisplayName()), "lines", lines);
    }

    private static JsonArray bossbars() {
        JsonArray bars = new JsonArray();
        Port.bossBars().events.values().forEach(bar -> bars.add(Json.of("text", Texts.plain(bar.getName()), "icons", Texts.icons(bar.getName()),
            "progress", bar.getProgress(), "color", bar.getColor().getName(), "style", bar.getOverlay().getName())));
        return bars.isEmpty() ? null : bars;
    }

    private static JsonObject tab() {
        PlayerTabOverlay tab = Port.tabList();
        List<String> names = tab.getPlayerInfos().stream().limit(80).map(info -> Texts.plain(tab.getNameForDisplay(info)) + " (" + info.getLatency() + " ms)").toList();
        return Json.of("header", Texts.plain(tab.header), "players", names, "footer", Texts.plain(tab.footer));
    }

    // ------------------------------------------------------------ items
    static JsonObject item(ItemStack stack) {
        if (stack.isEmpty()) {
            return null;
        }
        Identifier id = BuiltInRegistries.ITEM.getKey(stack.getItem());
        Identifier model = stack.get(DataComponents.ITEM_MODEL);
        JsonObject out = Json.of("item", id, "count", stack.getCount() == 1 ? null : stack.getCount(), "name", Texts.plain(stack.getHoverName()), "icons", Texts.icons(stack.getHoverName()));
        var lore = stack.get(DataComponents.LORE);
        if (lore != null && !lore.lines().isEmpty()) {
            Json.put(out, "lore", lore.lines().stream().map(Texts::plain).toList());
        }
        if (model != null && !model.equals(id)) {
            Json.put(out, "model", model);
        }
        if (model != null && !game().getModelManager().bakedItemStackModels.containsKey(model)) {
            Json.put(out, "model_missing", true);
        }
        CustomModelData data = stack.get(DataComponents.CUSTOM_MODEL_DATA);
        if (data != null) {
            Json.put(out, "custom_model_data", data.strings().isEmpty() ? data.floats() : data.strings());
        }
        if (stack.isDamaged()) {
            Json.put(out, "damage", stack.getDamageValue() + "/" + stack.getMaxDamage());
        }
        return out;
    }

    // ------------------------------------------------------------ screens
    static String kind(Screen screen) {
        return switch (screen) {
            case DialogScreen<?> s -> "dialog";
            case WaitingForResponseScreen s -> "dialog waiting for the server";
            case InventoryScreen s -> "inventory";
            case CreativeModeInventoryScreen s -> "creative inventory";
            case AbstractContainerScreen<?> s -> "container";
            case ChatScreen s -> "chat";
            case BookViewScreen s -> "book";
            case AbstractSignEditScreen s -> "sign";
            case TitleScreen s -> "main menu";
            case PauseScreen s -> "pause menu";
            case DeathScreen s -> "death";
            case ConnectScreen s -> "connecting";
            case DisconnectedScreen s -> "disconnected";
            case ConfirmScreen s -> "question";
            default -> "screen";
        };
    }

    static JsonObject screen(boolean everything) {
        Screen screen = Port.screen();
        JsonObject out = Json.of("open", screen != null, "gui_width", game().getWindow().getGuiScaledWidth(), "gui_height", game().getWindow().getGuiScaledHeight(),
            "gui_scale", game().getWindow().getGuiScale());
        if (Port.loading()) {
            Json.put(out, "loading", "the game is loading resource packs");
        }
        if (screen == null) {
            return out;
        }
        Json.put(out, "kind", kind(screen), "title", Texts.plain(screen.getTitle()), "title_icons", Texts.icons(screen.getTitle()));
        JsonArray parts = new JsonArray();
        widgets(screen, widget -> {
            JsonObject part = widget(widget);
            if (part != null && (widget.visible || everything)) {
                parts.add(part);
            }
        });
        if (!parts.isEmpty()) {
            Json.put(out, "parts", parts);
        }
        if (screen instanceof AbstractContainerScreen<?> container) {
            JsonArray chest = new JsonArray();
            JsonArray own = new JsonArray();
            int slots = 0;
            for (Slot slot : container.getMenu().slots) {
                boolean mine = slot.container instanceof Inventory;
                slots += mine ? 0 : 1;
                JsonObject item = item(slot.getItem());
                if (item == null && !everything) {
                    continue;
                }
                JsonObject one = Json.of("slot", slot.index, "x", container.leftPos + slot.x + 8, "y", container.topPos + slot.y + 8);
                if (item != null) {
                    item.entrySet().forEach(entry -> one.add(entry.getKey(), entry.getValue()));
                }
                (mine ? own : chest).add(one);
            }
            Json.put(out, "slots", slots, "items", chest, "own_items", own.isEmpty() ? null : own, "cursor", item(container.getMenu().getCarried()));
        }
        return out;
    }

    /** All parts of a screen, also inside lists and scroll areas. */
    static void widgets(ContainerEventHandler parent, Consumer<AbstractWidget> each) {
        for (GuiEventListener child : parent.children()) {
            if (child instanceof AbstractWidget widget) {
                each.accept(widget);
            }
            if (child instanceof ContainerEventHandler inner) {
                widgets(inner, each);
            }
        }
    }

    static String value(AbstractWidget widget) {
        return switch (widget) {
            case EditBox box -> box.getValue();
            case MultiLineEditBox box -> box.getValue();
            case Checkbox box -> box.selected() ? "on" : "off";
            case CycleButton<?> cycle -> String.valueOf(cycle.getValue());
            case AbstractSliderButton slider -> Math.round(slider.value * 100) + "%";
            default -> null;
        };
    }

    private static JsonObject widget(AbstractWidget widget) {
        String kind = switch (widget) {
            case EditBox w -> "text field";
            case MultiLineEditBox w -> "text area";
            case Checkbox w -> "checkbox";
            case CycleButton<?> w -> "option button";
            case AbstractSliderButton w -> "slider";
            case AbstractButton w -> "button";
            case AbstractStringWidget w -> "text";
            case ItemDisplayWidget w -> "item picture";
            case AbstractSelectionList<?> w -> "list";
            default -> null;
        };
        Component message = widget.getMessage();
        String text = Texts.plain(message);
        if (kind == null && (text == null || text.isEmpty())) {
            return null;                                        // only a frame around other parts
        }
        boolean control = !(widget instanceof AbstractStringWidget) && !(widget instanceof ItemDisplayWidget);
        return Json.of("kind", kind == null ? "part" : kind, "text", text, "icons", message == null ? null : Texts.icons(message), "value", value(widget),
            "active", control ? widget.active : null, "visible", widget.visible ? null : false, "focused", widget.isFocused() && control ? true : null,
            "x", widget.getX() + widget.getWidth() / 2, "y", widget.getY() + widget.getHeight() / 2, "width", widget.getWidth(), "height", widget.getHeight());
    }

    // ------------------------------------------------------------ the world
    static JsonObject entity(Entity entity) {
        JsonObject out = Json.of("id", entity.getId(), "type", BuiltInRegistries.ENTITY_TYPE.getKey(entity.getType()).getPath(),
            "name", entity.hasCustomName() || entity instanceof net.minecraft.world.entity.player.Player ? Texts.plain(entity.getDisplayName()) : null,
            "x", entity.getX(), "y", entity.getY(), "z", entity.getZ(), "distance", game().player == null ? null : entity.distanceTo(game().player));
        if (entity instanceof Display.TextDisplay display) {
            Json.put(out, "text", Texts.plain(display.getText()), "icons", Texts.icons(display.getText()));
        } else if (entity instanceof Display.ItemDisplay display) {
            Json.put(out, "shows", item(display.getItemStack()));
        } else if (entity instanceof Display.BlockDisplay display) {
            Json.put(out, "shows", BuiltInRegistries.BLOCK.getKey(display.getBlockState().getBlock()));
        } else if (entity instanceof LivingEntity living) {
            Json.put(out, "health", living.getHealth(), "held", item(living.getMainHandItem()), "head", item(living.getItemBySlot(net.minecraft.world.entity.EquipmentSlot.HEAD)));
        } else if (entity instanceof net.minecraft.world.entity.item.ItemEntity dropped) {
            Json.put(out, "shows", item(dropped.getItem()));
        }
        return out;
    }

    static List<Entity> near(double radius, String words) throws Eyes.Refused {
        LocalPlayer me = player();
        List<Entity> found = new ArrayList<>();
        for (Entity entity : game().level.entitiesForRendering()) {
            if (entity != me && entity.distanceTo(me) <= radius && (words == null || matches(entity, words))) {
                found.add(entity);
            }
        }
        found.sort(Comparator.comparingDouble(entity -> entity.distanceToSqr(me)));
        return found;
    }

    static boolean matches(Entity entity, String words) {
        return words.equals(String.valueOf(entity.getId())) || words.toLowerCase(Locale.ROOT).replace("minecraft:", "").equals(BuiltInRegistries.ENTITY_TYPE.getKey(entity.getType()).getPath())
            || Texts.contains(Texts.plain(entity.getDisplayName()), words) || entity instanceof Display.TextDisplay display && Texts.contains(Texts.plain(display.getText()), words);
    }

    static boolean packsBusy() {
        if (Port.loading()) {
            return true;
        }
        for (var pack : game().getDownloadedPackSource().manager.packs) {
            if (!pack.isRemoved() && !pack.activationStatus.name().equals("ACTIVE")) {
                return true;
            }
        }
        return false;
    }
}
