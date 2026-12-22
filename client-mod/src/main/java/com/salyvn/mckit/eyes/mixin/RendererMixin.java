package com.salyvn.mckit.eyes.mixin;

import com.salyvn.mckit.eyes.Lens;
import net.minecraft.client.Camera;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.renderer.GameRenderer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(GameRenderer.class)
abstract class RendererMixin {
    /** The option stops at 30 to 110 degrees; a close-up of a model wants 15. */
    @Inject(method = "getFov", at = @At("HEAD"), cancellable = true)
    private void mckitEyes$fieldOfView(Camera camera, float partial, boolean world, CallbackInfoReturnable<Float> info) {
        if (world && Lens.fov > 0) {
            info.setReturnValue(Lens.fov);
        }
    }

    /** The black line around the block under the crosshair does not belong in a picture. */
    @Inject(method = "shouldRenderBlockOutline", at = @At("HEAD"), cancellable = true)
    private void mckitEyes$outline(CallbackInfoReturnable<Boolean> info) {
        if (Lens.noHud) {
            info.setReturnValue(false);
        }
    }

    /** A free camera shows the world, not the menu that happens to be open. The menu stays open for the server and the player. */
    @Redirect(method = "render", at = @At(value = "INVOKE", target = "Lnet/minecraft/client/gui/screens/Screen;renderWithTooltipAndSubtitles(Lnet/minecraft/client/gui/GuiGraphics;IIF)V"))
    private void mckitEyes$screen(Screen screen, GuiGraphics graphics, int mouseX, int mouseY, float delta) {
        if (!Lens.noScreen) {
            screen.renderWithTooltipAndSubtitles(graphics, mouseX, mouseY, delta);
        }
    }
}
