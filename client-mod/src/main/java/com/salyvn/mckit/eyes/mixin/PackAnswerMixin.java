package com.salyvn.mckit.eyes.mixin;

import com.salyvn.mckit.eyes.Journal;
import java.util.UUID;
import net.minecraft.network.protocol.common.ServerboundResourcePackPacket;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(ServerboundResourcePackPacket.class)
abstract class PackAnswerMixin {
    /** What this client told the server about its resource pack: accepted, loaded, failed. */
    @Inject(method = "<init>(Ljava/util/UUID;Lnet/minecraft/network/protocol/common/ServerboundResourcePackPacket$Action;)V", at = @At("RETURN"))
    private void mckitEyes$answer(UUID id, ServerboundResourcePackPacket.Action action, CallbackInfo info) {
        Journal.packAnswer(id, action.name().toLowerCase(java.util.Locale.ROOT));
    }
}
