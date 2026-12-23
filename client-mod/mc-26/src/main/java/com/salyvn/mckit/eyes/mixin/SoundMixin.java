package com.salyvn.mckit.eyes.mixin;

import com.salyvn.mckit.eyes.Events;
import com.salyvn.mckit.eyes.Port;
import net.minecraft.client.resources.sounds.SoundInstance;
import net.minecraft.client.sounds.SoundEngine;
import net.minecraft.client.sounds.SoundManager;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(SoundEngine.class)
abstract class SoundMixin {
    @Shadow
    @Final
    private SoundManager soundManager;

    /** Before the engine asks whether there is a loudspeaker, a volume and a file: the caption needs none of them. */
    @Inject(method = "play", at = @At("HEAD"))
    private void mckitEyes$hear(SoundInstance sound, CallbackInfoReturnable<SoundEngine.PlayResult> info) {
        Events.sound(sound, Port.known(sound, soundManager));        // volume and distance belong to the file, so choose it first; the engine then does the same
    }
}
