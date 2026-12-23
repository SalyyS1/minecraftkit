package com.salyvn.mckit.eyes;

import com.mojang.blaze3d.platform.InputConstants;
import com.mojang.blaze3d.platform.NativeImage;
import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.brigadier.tree.CommandNode;
import java.util.List;
import java.util.function.Consumer;
import net.minecraft.client.Camera;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Screenshot;
import net.minecraft.client.gui.components.BossHealthOverlay;
import net.minecraft.client.gui.components.PlayerTabOverlay;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.input.CharacterEvent;
import net.minecraft.client.input.MouseButtonInfo;
import net.minecraft.client.resources.sounds.SoundInstance;
import net.minecraft.client.sounds.SoundManager;
import net.minecraft.client.sounds.WeighedSoundEvents;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.HoverEvent;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.block.entity.SignBlockEntity;
import net.minecraft.world.scores.DisplaySlot;
import net.minecraft.world.scores.PlayerTeam;

/**
 * Minecraft 26.3 and later. What has another name, place or shape in 1.21.11 stands here and in the mixins beside it, and the little
 * that differs between these versions in {@link Release}. Every other class of the mod is the same for all. All methods belong to the game thread.
 */
public final class Port {
    /** Keys held together with another one, in our own numbers. */
    static final int SHIFT = 1;
    static final int CTRL = 2;
    static final int ALT = 4;
    /** Nobody looks: the mixin of the game leaves the whole picture out. */
    private static boolean nothing;

    private Port() {
    }

    private static Minecraft game() {
        return Minecraft.getInstance();
    }

    // ------------------------------------------------------------ screens and HUD
    static Screen screen() {
        return game().gui.screen();
    }

    static void open(Screen next) {
        game().gui.setScreen(next);
    }

    /** The red picture of a loading game, or none. */
    static boolean loading() {
        return game().gui.overlay() != null;
    }

    static Component title() {
        return game().gui.hud.titleTime > 0 ? game().gui.hud.title : null;
    }

    static Component subtitle() {
        return game().gui.hud.titleTime > 0 ? game().gui.hud.subtitle : null;
    }

    static Component actionBar() {
        return game().gui.hud.overlayMessageTime > 0 ? game().gui.hud.overlayMessageString : null;
    }

    static BossHealthOverlay bossBars() {
        return game().gui.hud.getBossOverlay();
    }

    static PlayerTabOverlay tabList() {
        return game().gui.hud.getTabList();
    }

    static boolean hudHidden() {
        return game().gui.hud.isHidden();
    }

    static void hideHud(boolean hidden) {
        if (hidden != hudHidden()) {
            game().gui.hud.toggle();
        }
    }

    static ItemStack stack(HoverEvent.ShowItem shown) {
        return shown.item().create();
    }

    /** Hands over every piece of a text in its order. */
    static void pieces(Component text, Consumer<String> to) {
        Release.pieces(text, to);
    }

    // ------------------------------------------------------------ pictures
    static String renderer() {
        return RenderSystem.getDevice().getDeviceInfo().name();
    }

    /** Without pictures the game only counts its ticks. */
    static void drawNothing(boolean leaveOut) {
        nothing = leaveOut;
    }

    static boolean drewSomething() {
        return !nothing;
    }

    /** Asked by the mixin before every picture. */
    public static boolean drawsNothing() {
        return nothing;
    }

    /** After the window was given another size. The game then asks where the real mouse is; ours stays where it was. */
    static void resized() {
        double x = game().mouseHandler.xpos;
        double y = game().mouseHandler.ypos;
        game().resizeGui();
        game().mouseHandler.xpos = x;
        game().mouseHandler.ypos = y;
    }

    static void capture(Consumer<NativeImage> picture) {
        Screenshot.takeScreenshot(game().gameRenderer.mainRenderTarget(), picture);
    }

    static boolean worldDrawn() {
        return game().levelRenderer.hasRenderedAllSections();
    }

    static int drawnSections() {
        return game().levelExtractor.countRenderedSections();
    }

    static Camera camera() {
        return game().gameRenderer.mainCamera();
    }

    static float fov() {
        float now = camera().getFov();
        return now > 0 ? now : 70;
    }

    // ------------------------------------------------------------ mouse and keyboard
    /** button: 0 left, 1 right, 2 middle. The game counts 1 left, 2 middle, 3 right. */
    static void mouse(int button, boolean down, int held) {
        press(button == 0 ? 1 : button == 1 ? 3 : 2, down, held);
    }

    private static void press(int button, boolean down, int held) {
        game().mouseHandler.onButton(game().getWindow().handle(), new MouseButtonInfo(button, bits(held)), down ? 1 : 0);
    }

    static void key(InputConstants.Key key, boolean down, int held) {
        if (key.getType() == InputConstants.Type.MOUSE) {
            press(key.getValue(), down, held);
        } else {
            game().keyboardHandler.keyPress(game().getWindow().handle(), down ? 1 : 0, Release.press(key.getValue(), letterOf(key.getValue()), bits(held)));
        }
    }

    static void letter(int codePoint) {
        game().keyboardHandler.charTyped(game().getWindow().handle(), new CharacterEvent(codePoint));
    }

    static void newLine() {
        key(InputConstants.Type.KEYBOARD.getOrCreate(InputConstants.KEY_RETURN), true, 0);
    }

    /** The left one of each pair of keys, in the bits of SDL. */
    private static int bits(int held) {
        return ((held & SHIFT) != 0 ? 0x1 : 0) | ((held & CTRL) != 0 ? 0x40 : 0) | ((held & ALT) != 0 ? 0x100 : 0);
    }

    /** The game knows keys by their place on the board, and shortcuts such as Ctrl+A by their letter. */
    private static int letterOf(int place) {
        if (place >= 4 && place <= 29) {
            return 'a' + place - 4;
        }
        if (place >= 30 && place <= 39) {
            return place == 39 ? '0' : '1' + place - 30;
        }
        return switch (place) {
            case 40 -> 13;
            case 41 -> 27;
            case 42 -> 8;
            case 43 -> 9;
            case 44 -> 32;
            default -> place | 1 << 30;
        };
    }

    // ------------------------------------------------------------ the world
    /** Chooses one of the files of a sound, and says what the packs know about it; null when they do not know it. */
    public static WeighedSoundEvents known(SoundInstance sound, SoundManager all) {
        return Release.known(sound, all);
    }

    /** The list at the side for the colour of a team. */
    static DisplaySlot sideOf(PlayerTeam team) {
        return team.getColor().map(net.minecraft.world.scores.TeamColor::displaySlot).orElse(null);
    }

    /** The lines on the side of a sign that faces the player. */
    static List<Component> written(SignBlockEntity sign, Player reader) {
        return sign.getText(sign.getSlotPlayerIsFacing(reader)).getMessages(false);
    }

    static boolean chunkArrived(ChunkPos at) {
        return game().level.getChunkSource().hasChunk(at.x(), at.z());
    }

    static long timeOfDay() {
        return Math.floorMod(game().level.getDefaultClockTime(), 24000L);
    }

    /** The commands this player may use, as the server told them. */
    static CommandNode<?> commands() {
        return Release.commands(game().player.connection);
    }

    static void leave() {
        game().disconnectFromWorld(Component.empty());
    }
}
