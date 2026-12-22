package io.github.salyys1.seasons.petalrush;

import com.sun.net.httpserver.HttpServer;
import net.kyori.adventure.resource.ResourcePackInfo;
import net.kyori.adventure.resource.ResourcePackRequest;
import net.kyori.adventure.text.Component;

import java.io.IOException;
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Serves the resource packs over HTTP. The address of a pack contains its hash, so clients keep it until it changes. */
final class Packs implements AutoCloseable {
    /** Later packs win where two have the same file. */
    private static final List<String> FILES = List.of("1-four-seasons-resources.zip", "2-server-effects-pack.zip", "3-petal-rush-resources.zip");

    private final HttpServer http;
    private final ExecutorService threads = Executors.newVirtualThreadPerTaskExecutor();
    private final List<ResourcePackInfo> infos = new ArrayList<>();

    Packs(Config config) throws IOException {
        http = HttpServer.create(new InetSocketAddress(config.address(), config.packPort()), 0);
        http.setExecutor(threads);
        for (String name : FILES) {
            byte[] data;
            try (InputStream in = Packs.class.getResourceAsStream("/packs/" + name)) {
                if (in == null) throw new IOException(name + " is missing in the jar; see Build in the README");
                data = in.readAllBytes();
            }
            String hash = sha1(data);
            http.createContext("/" + hash + ".zip", exchange -> {
                try (exchange) {
                    exchange.getResponseHeaders().add("Content-Type", "application/zip");
                    exchange.sendResponseHeaders(200, data.length);
                    exchange.getResponseBody().write(data);
                }
            });
            infos.add(ResourcePackInfo.resourcePackInfo(UUID.nameUUIDFromBytes(data),
                    URI.create("http://" + config.packAddress() + ":" + config.packPort() + "/" + hash + ".zip"), hash));
        }
        http.start();
    }

    /** Sent while the player still sees the loading screen: the world appears with everything in place. */
    ResourcePackRequest request(Component prompt) {
        return ResourcePackRequest.resourcePackRequest().packs(infos).prompt(prompt).required(true).replace(true).build();
    }

    static String sha1(byte[] data) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-1").digest(data));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    @Override
    public void close() {
        http.stop(0);
        threads.close();
    }
}
