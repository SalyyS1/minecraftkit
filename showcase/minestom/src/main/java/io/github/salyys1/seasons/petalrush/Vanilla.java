package io.github.salyys1.seasons.petalrush;

import com.google.gson.JsonElement;
import com.google.gson.JsonParser;
import net.minestom.server.ServerProcess;
import net.minestom.server.codec.Codec;
import net.minestom.server.codec.Transcoder;
import net.minestom.server.registry.RegistryTranscoder;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

/** Reads data pack files (dialogs, biomes, dimension types) with the codecs of Minestom. */
final class Vanilla {
    private Vanilla() {
    }

    static <T> T read(ServerProcess server, Codec<T> codec, String resource) throws IOException {
        try (InputStream in = Vanilla.class.getResourceAsStream(resource)) {
            if (in == null) throw new IOException(resource + " is missing in the jar; see Build in the README");
            JsonElement json = JsonParser.parseReader(new InputStreamReader(in, StandardCharsets.UTF_8));
            return codec.decode(new RegistryTranscoder<>(Transcoder.JSON, server), json).orElseThrow(resource);
        }
    }
}
