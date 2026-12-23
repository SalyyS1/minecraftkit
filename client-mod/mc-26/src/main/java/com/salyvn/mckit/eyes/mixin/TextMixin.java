package com.salyvn.mckit.eyes.mixin;

import com.salyvn.mckit.eyes.Texts;
import net.minecraft.client.renderer.state.gui.GuiRenderState;
import net.minecraft.client.renderer.state.gui.GuiTextRenderState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(GuiRenderState.class)
abstract class TextMixin {
    /** Every text of the interface passes here, whoever draws it. */
    @Inject(method = "addText", at = @At("HEAD"))
    private void mckitEyes$text(GuiTextRenderState text, CallbackInfo info) {
        Texts.drawn(text.font, text.text, text.pose, text.x, text.y, text.scissor);
    }
}
