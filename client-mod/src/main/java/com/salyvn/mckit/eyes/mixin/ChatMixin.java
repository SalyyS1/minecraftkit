package com.salyvn.mckit.eyes.mixin;

import com.salyvn.mckit.eyes.Journal;
import com.salyvn.mckit.eyes.Lens;
import net.minecraft.client.GuiMessageTag;
import net.minecraft.client.gui.components.ChatComponent;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.MessageSignature;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(ChatComponent.class)
abstract class ChatMixin {
    @Inject(method = "addMessage(Lnet/minecraft/network/chat/Component;Lnet/minecraft/network/chat/MessageSignature;Lnet/minecraft/client/GuiMessageTag;)V", at = @At("HEAD"), cancellable = true)
    private void mckitEyes$remember(Component message, MessageSignature signature, GuiMessageTag tag, CallbackInfo info) {
        if (Lens.ownAnswer(message)) {
            info.cancel();
        } else {
            Journal.said("chat", message);
        }
    }
}
