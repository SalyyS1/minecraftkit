package com.salyvn.mckit.eyes.mixin;

import com.mojang.blaze3d.platform.FramerateLimitTracker;
import com.salyvn.mckit.eyes.Eyes;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(FramerateLimitTracker.class)
abstract class FramerateMixin {
    /** Nobody looks between two commands, so the client leaves the processor to the rest of the computer. */
    @Inject(method = "getFramerateLimit", at = @At("RETURN"), cancellable = true)
    private void mckitEyes$rest(CallbackInfoReturnable<Integer> info) {
        info.setReturnValue(Eyes.frameLimit(info.getReturnValue()));
    }
}
