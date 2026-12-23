package com.salyvn.mckit.eyes.mixin;

import com.mojang.blaze3d.systems.RenderSystem;
import com.salyvn.mckit.eyes.Eyes;
import com.salyvn.mckit.eyes.Port;
import net.minecraft.client.FramerateLimiter;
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

    /** Nobody looks: no picture at all, only the pause between two of them and what waits for the graphics card. */
    @Inject(method = "renderFrame", at = @At("HEAD"), cancellable = true)
    private void mckitEyes$noPicture(boolean advance, CallbackInfo info) {
        if (Port.drawsNothing()) {
            RenderSystem.executePendingTasks();
            FramerateLimiter.limitDisplayFPS(Math.min(260, Minecraft.getInstance().getFramerateLimitTracker().getFramerateLimit()));
            info.cancel();
        }
    }

    @Inject(method = "stop", at = @At("HEAD"))
    private void mckitEyes$stop(CallbackInfo info) {
        Eyes.close();
    }
}
