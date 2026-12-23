package com.salyvn.mckit.eyes.mixin;

import com.salyvn.mckit.eyes.Lens;
import com.salyvn.mckit.eyes.Texts;
import net.minecraft.client.gui.Gui;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.screens.Screen;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

@Mixin(Gui.class)
abstract class GuiMixin {
    /** A free camera shows the world, not the menu that happens to be open. The menu stays open for the server and the player. */
    @Redirect(method = "extractRenderState", at = @At(value = "INVOKE", target = "Lnet/minecraft/client/gui/screens/Screen;extractRenderStateWithTooltipAndSubtitles(Lnet/minecraft/client/gui/GuiGraphicsExtractor;IIF)V"))
    private void mckitEyes$screen(Screen screen, GuiGraphicsExtractor graphics, int mouseX, int mouseY, float delta) {
        if (!Lens.noScreen) {
            Texts.nowDraws("window");
            screen.extractRenderStateWithTooltipAndSubtitles(graphics, mouseX, mouseY, delta);
        }
        Texts.nowDraws("top");
    }
}
