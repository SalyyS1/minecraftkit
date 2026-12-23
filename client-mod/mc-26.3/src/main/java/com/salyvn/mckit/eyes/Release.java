package com.salyvn.mckit.eyes;

import com.mojang.brigadier.tree.CommandNode;
import java.util.Optional;
import java.util.function.Consumer;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.multiplayer.ClientPacketListener;
import net.minecraft.client.resources.sounds.SoundInstance;
import net.minecraft.client.sounds.SoundManager;
import net.minecraft.client.sounds.WeighedSoundEvents;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.Style;

/** The little that only Minecraft 26.3 has in this shape. */
final class Release {
    private Release() {
    }

    static KeyEvent press(int place, int letter, int held) {
        return new KeyEvent(place, letter, held);
    }

    static void pieces(Component text, Consumer<String> to) {
        text.visit((style, piece) -> {
            to.accept(piece);
            return Optional.<Boolean>empty();
        }, Style.EMPTY);
    }

    static WeighedSoundEvents known(SoundInstance sound, SoundManager all) {
        return sound.getOrResolve(all);
    }

    static CommandNode<?> commands(ClientPacketListener server) {
        return server.getCommands().getRoot();
    }
}
