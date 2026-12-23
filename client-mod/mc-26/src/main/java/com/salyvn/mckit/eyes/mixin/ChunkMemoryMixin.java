package com.salyvn.mckit.eyes.mixin;

import com.mojang.blaze3d.vertex.UberGpuBuffer;
import com.salyvn.mckit.eyes.Eyes;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyVariable;

@Mixin(UberGpuBuffer.class)
abstract class ChunkMemoryMixin {
    /**
     * The game takes 160 MB of graphics memory for each kind of block at once. Without a graphics card that is ordinary memory, nearly half a
     * gigabyte before the first block is drawn. An invisible client takes an eighth and more pieces when it needs them; the largest chunk still fits.
     */
    @ModifyVariable(method = "<init>", at = @At("HEAD"), argsOnly = true, ordinal = 1)
    private static int mckitEyes$smaller(int heapSize) {
        return Eyes.INVISIBLE ? Math.max(4 << 20, heapSize / 8) : heapSize;
    }
}
