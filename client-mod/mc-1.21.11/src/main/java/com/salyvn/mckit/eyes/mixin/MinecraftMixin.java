package com.salyvn.mckit.eyes.mixin;

import com.salyvn.mckit.eyes.Eyes;
import net.minecraft.client.Minecraft;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(Minecraft.class)
abstract class MinecraftMixin {
    @Inject(method = "tick", at = @At("HEAD"))
    private void mckitEyes$tick(CallbackInfo info) {
        Eyes.beforeTick();
    }

    @Inject(method = "tick", at = @At("RETURN"))
    private void mckitEyes$ticked(CallbackInfo info) {
        Eyes.afterTick();
    }

    @Inject(method = "runTick", at = @At("RETURN"))
    private void mckitEyes$frame(boolean advance, CallbackInfo info) {
        Eyes.afterFrame();
    }

    @Inject(method = "stop", at = @At("HEAD"))
    private void mckitEyes$stop(CallbackInfo info) {
        Eyes.close();
    }
}
