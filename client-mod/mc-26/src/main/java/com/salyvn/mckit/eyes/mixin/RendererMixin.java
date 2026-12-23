package com.salyvn.mckit.eyes.mixin;

import com.salyvn.mckit.eyes.Lens;
import net.minecraft.client.renderer.GameRenderer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(GameRenderer.class)
abstract class RendererMixin {
    /** The black line around the block under the crosshair does not belong in a picture. */
    @Inject(method = "shouldRenderBlockOutline", at = @At("HEAD"), cancellable = true)
    private void mckitEyes$outline(CallbackInfoReturnable<Boolean> info) {
        if (Lens.noHud) {
            info.setReturnValue(false);
        }
    }
}
