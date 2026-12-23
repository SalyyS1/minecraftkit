package com.salyvn.mckit.eyes.mixin;

import com.salyvn.mckit.eyes.Lens;
import net.minecraft.client.DeltaTracker;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyVariable;

@Mixin(DeltaTracker.Timer.class)
abstract class ClockMixin {
    /** While a film is recorded every picture moves the game on by the same step, however long the picture took to draw. */
    @ModifyVariable(method = "advanceGameTime", at = @At("HEAD"), argsOnly = true, ordinal = 0)
    private long mckitEyes$filmClock(long now) {
        return Lens.clock(now);
    }

    /** Asked right after the other one, for the same picture. */
    @ModifyVariable(method = "advanceRealTime", at = @At("HEAD"), argsOnly = true, ordinal = 0)
    private long mckitEyes$sameClock(long now) {
        return Lens.sameClock(now);
    }
}
