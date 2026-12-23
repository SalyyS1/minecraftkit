package com.salyvn.mckit.eyes.mixin;

import com.salyvn.mckit.eyes.Lens;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.components.toasts.SystemToast;
import net.minecraft.client.gui.components.toasts.Toast;
import net.minecraft.client.gui.components.toasts.ToastManager;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(ToastManager.class)
abstract class ToastMixin {
    /** Every test server without login gets "Chat messages can't be verified", for ten seconds and over the menu that is tested. */
    @Inject(method = "addToast", at = @At("HEAD"), cancellable = true)
    private void mckitEyes$unwanted(Toast toast, CallbackInfo info) {
        if (toast.getToken() == SystemToast.SystemToastId.UNSECURE_SERVER_WARNING) {
            info.cancel();
        }
    }

    @Inject(method = "extractRenderState", at = @At("HEAD"), cancellable = true)
    private void mckitEyes$hide(GuiGraphicsExtractor graphics, CallbackInfo info) {
        if (Lens.noHud) {
            info.cancel();
        }
    }
}
