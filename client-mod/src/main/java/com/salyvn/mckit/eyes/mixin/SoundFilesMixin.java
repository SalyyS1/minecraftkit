package com.salyvn.mckit.eyes.mixin;

import com.salyvn.mckit.eyes.Eyes;
import net.minecraft.client.resources.sounds.Sound;
import net.minecraft.client.sounds.SoundManager;
import net.minecraft.resources.Identifier;
import net.minecraft.server.packs.resources.ResourceProvider;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(SoundManager.class)
abstract class SoundFilesMixin {
    /** Without the game's own sound files it would write 4000 warnings at every loading. Missing files of a server pack are still told. */
    @Inject(method = "validateSoundResource", at = @At("HEAD"), cancellable = true)
    private static void mckitEyes$leftOut(Sound sound, Identifier event, ResourceProvider files, CallbackInfoReturnable<Boolean> info) {
        if (Eyes.NO_SOUNDS && sound.getPath().getNamespace().equals("minecraft") && files.getResource(sound.getPath()).isEmpty()) {
            info.setReturnValue(false);
        }
    }
}
