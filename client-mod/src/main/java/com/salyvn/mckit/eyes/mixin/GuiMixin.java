package com.salyvn.mckit.eyes.mixin;

import com.salyvn.mckit.eyes.Journal;
import net.minecraft.client.gui.Gui;
import net.minecraft.network.chat.Component;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(Gui.class)
abstract class GuiMixin {
    @Inject(method = "setTitle", at = @At("HEAD"))
    private void mckitEyes$title(Component text, CallbackInfo info) {
        Journal.said("title", text);
    }

    @Inject(method = "setSubtitle", at = @At("HEAD"))
    private void mckitEyes$subtitle(Component text, CallbackInfo info) {
        Journal.said("subtitle", text);
    }

    @Inject(method = "setOverlayMessage", at = @At("HEAD"))
    private void mckitEyes$actionBar(Component text, boolean animated, CallbackInfo info) {
        Journal.said("actionbar", text);
    }
}
