package com.salyvn.mckit.eyes;

import com.mojang.blaze3d.platform.InputConstants;
import com.mojang.blaze3d.platform.NativeImage;
import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.brigadier.tree.CommandNode;
import java.util.Optional;
import java.util.function.Consumer;
import net.minecraft.client.Camera;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Screenshot;
import net.minecraft.client.gui.components.BossHealthOverlay;
import net.minecraft.client.gui.components.PlayerTabOverlay;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.input.CharacterEvent;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonInfo;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.HoverEvent;
import net.minecraft.network.chat.Style;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.block.entity.SignBlockEntity;
import net.minecraft.world.scores.DisplaySlot;
import net.minecraft.world.scores.PlayerTeam;

/**
 * Minecraft 1.21.11. What has another name, place or shape in another version of the game stands here and in the mixins beside it;
 * every other class of the mod is the same for all versions. All methods belong to the game thread.
 */
public final class Port {
    /** Keys held together with another one, in our own numbers. */
    static final int SHIFT = 1;
    static final int CTRL = 2;
    static final int ALT = 4;
    /** The angle of the last picture of the world, from the mixin of the renderer. */
    private static float fov = 70;

    private Port() {
    }

    private static Minecraft game() {
        return Minecraft.getInstance();
    }

    // ------------------------------------------------------------ screens and HUD
    static Screen screen() {
        return game().screen;
    }

    static void open(Screen next) {
        game().setScreen(next);
    }

    /** The red picture of a loading game, or none. */
    static boolean loading() {
        return game().getOverlay() != null;
    }

    static Component title() {
        return game().gui.titleTime > 0 ? game().gui.title : null;
    }

    static Component subtitle() {
        return game().gui.titleTime > 0 ? game().gui.subtitle : null;
    }

    static Component actionBar() {
        return game().gui.overlayMessageTime > 0 ? game().gui.overlayMessageString : null;
    }

    static BossHealthOverlay bossBars() {
        return game().gui.getBossOverlay();
    }

    static PlayerTabOverlay tabList() {
        return game().gui.getTabList();
    }

    static boolean hudHidden() {
        return game().options.hideGui;
    }

    static void hideHud(boolean hidden) {
        game().options.hideGui = hidden;
    }

    static ItemStack stack(HoverEvent.ShowItem shown) {
        return shown.item();
    }

    /** Hands over every piece of a text in its order. */
    static void pieces(Component text, Consumer<String> to) {
        text.visit((style, piece) -> {
            to.accept(piece);
            return Optional.<Boolean>empty();
        }, Style.EMPTY);
    }

    // ------------------------------------------------------------ pictures
    static String renderer() {
        return RenderSystem.getDevice().getRenderer();
    }

    /** Without pictures the game only counts its ticks. */
    static void drawNothing(boolean nothing) {
        game().noRender = nothing;
    }

    static boolean drewSomething() {
        return !game().noRender;
    }

    /** After the window was given another size. */
    static void resized() {
        game().resizeDisplay();
    }

    static void capture(Consumer<NativeImage> picture) {
        Screenshot.takeScreenshot(game().getMainRenderTarget(), picture);
    }

    static boolean worldDrawn() {
        return game().levelRenderer.hasRenderedAllSections();
    }

    static int drawnSections() {
        return game().levelRenderer.countRenderedSections();
    }

    static Camera camera() {
        return game().gameRenderer.getMainCamera();
    }

    static float fov() {
        return fov;
    }

    public static void fov(float now) {
        fov = now;
    }

    // ------------------------------------------------------------ mouse and keyboard
    /** button: 0 left, 1 right, 2 middle. */
    static void mouse(int button, boolean down, int held) {
        game().mouseHandler.onButton(game().getWindow().handle(), new MouseButtonInfo(button, held), down ? 1 : 0);
    }

    static void key(InputConstants.Key key, boolean down, int held) {
        if (key.getType() == InputConstants.Type.MOUSE) {
            mouse(key.getValue(), down, held);
        } else {
            game().keyboardHandler.keyPress(game().getWindow().handle(), down ? 1 : 0, new KeyEvent(key.getValue(), 0, held));
        }
    }

    static void letter(int codePoint) {
        game().keyboardHandler.charTyped(game().getWindow().handle(), new CharacterEvent(codePoint, 0));
    }

    static void newLine() {
        game().keyboardHandler.keyPress(game().getWindow().handle(), 1, new KeyEvent(InputConstants.KEY_RETURN, 0, 0));
    }

    // ------------------------------------------------------------ the world
    /** The list at the side for the colour of a team. */
    static DisplaySlot sideOf(PlayerTeam team) {
        return DisplaySlot.teamColorToSlot(team.getColor());
    }

    /** The lines on the side of a sign that faces the player. */
    static Component[] written(SignBlockEntity sign, Player reader) {
        return sign.getText(sign.isFacingFrontText(reader)).getMessages(false);
    }

    static boolean chunkArrived(ChunkPos at) {
        return game().level.getChunkSource().hasChunk(at.x, at.z);
    }

    static long timeOfDay() {
        return game().level.getDayTime() % 24000;
    }

    /** The commands this player may use, as the server told them. */
    static CommandNode<?> commands() {
        return game().player.connection.getCommands().getRoot();
    }

    static void leave() {
        game().disconnectFromWorld(Component.empty());
    }
}
