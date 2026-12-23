package com.salyvn.mckit.eyes;

import com.google.gson.JsonObject;
import com.google.gson.JsonParseException;
import com.google.gson.JsonParser;
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.attribute.PosixFilePermissions;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.HexFormat;
import java.util.concurrent.Semaphore;

/**
 * One JSON object per line in, one per line out, on 127.0.0.1 only. Every request carries the token from the file
 * mckit-eyes.json in the game folder (or where the launcher wants it), so a web page or another user of the computer cannot use the port.
 */
final class ControlServer {
    private static final int LONGEST_LINE = 1 << 20;
    private final ServerSocket socket;
    private final byte[] token;
    private final Path file;
    private final Semaphore seats = new Semaphore(16);

    ControlServer(Path gameFolder) throws IOException {
        socket = new ServerSocket(Integer.getInteger("mckit.eyes.port", 0), 16, InetAddress.getByAddress("localhost", new byte[] {127, 0, 0, 1}));
        byte[] random = new byte[24];
        new SecureRandom().nextBytes(random);
        String secret = HexFormat.of().formatHex(random);
        token = secret.getBytes(StandardCharsets.UTF_8);
        String card = System.getProperty("mckit.eyes.card");        // our launcher has one place for it, whichever version runs
        file = card != null ? Path.of(card).toAbsolutePath().normalize() : gameFolder.toAbsolutePath().normalize().resolve("mckit-eyes.json");
        JsonObject content = Json.of("port", socket.getLocalPort(), "token", secret, "pid", ProcessHandle.current().pid(), "version", Commands.VERSION);
        Path draft = file.resolveSibling("mckit-eyes.json.new");
        Files.deleteIfExists(draft);
        if (draft.getFileSystem().supportedFileAttributeViews().contains("posix")) {
            Files.createFile(draft, PosixFilePermissions.asFileAttribute(PosixFilePermissions.fromString("rw-------")));
        }
        Files.writeString(draft, content.toString());
        Files.move(draft, file, StandardCopyOption.REPLACE_EXISTING);
        thread("mckit-eyes-port", this::accept);
        Eyes.LOG.info("MCKit Eyes listens on 127.0.0.1:{}", socket.getLocalPort());
    }

    private static void thread(String name, Runnable work) {
        Thread thread = new Thread(work, name);
        thread.setDaemon(true);
        thread.start();
    }

    private void accept() {
        while (!socket.isClosed()) {
            try {
                Socket guest = socket.accept();
                if (seats.tryAcquire()) {
                    thread("mckit-eyes-command", () -> serve(guest));
                } else {
                    guest.close();
                }
            } catch (IOException error) {
                if (!socket.isClosed()) {
                    Eyes.LOG.warn("Control port: {}", error.toString());
                }
            }
        }
    }

    private void serve(Socket guest) {
        try (guest;
             BufferedReader in = new BufferedReader(new InputStreamReader(guest.getInputStream(), StandardCharsets.UTF_8));
             BufferedWriter out = new BufferedWriter(new OutputStreamWriter(guest.getOutputStream(), StandardCharsets.UTF_8))) {
            guest.setTcpNoDelay(true);
            for (String line = read(in); line != null; line = read(in)) {
                JsonObject request;
                try {
                    request = JsonParser.parseString(line).getAsJsonObject();
                } catch (JsonParseException | IllegalStateException error) {
                    return;                                     // not our language, for example a browser: no answer at all
                }
                byte[] given = Json.text(request, "token", "").getBytes(StandardCharsets.UTF_8);
                if (!MessageDigest.isEqual(token, given)) {
                    send(out, Json.of("ok", false, "error", "wrong token"));
                    return;
                }
                answer(request, out);
            }
        } catch (IOException left) {
            // the other side closed the connection
        } finally {
            seats.release();
        }
    }

    /** The other side is not there any more, for example a program that listened to the events and ended. */
    private static final class Gone extends IOException {
    }

    private static String read(BufferedReader in) throws IOException {
        StringBuilder line = new StringBuilder();
        for (int c = in.read(); c != -1; c = in.read()) {
            if (c == '\n') {
                return line.toString();
            }
            if (line.length() >= LONGEST_LINE) {
                return null;
            }
            line.append((char) c);
        }
        return null;
    }

    private static void answer(JsonObject request, BufferedWriter out) throws IOException {
        JsonObject reply = new JsonObject();
        if (request.has("id")) {
            reply.add("id", request.get("id"));
        }
        boolean listens = Json.text(request, "cmd", "").equals("watch");       // it may stay open for hours and is no work
        (listens ? Eyes.WATCHING : Eyes.WORKING).incrementAndGet();
        Eyes.lastCommand = System.currentTimeMillis();
        try {
            JsonObject args = request.has("args") && request.get("args").isJsonObject() ? request.getAsJsonObject("args") : new JsonObject();
            JsonObject result = Commands.run(Json.text(request, "cmd", ""), args, event -> {
                JsonObject news = reply.deepCopy();
                Json.put(news, "event", event);
                try {
                    send(out, news);
                } catch (IOException left) {
                    throw new Gone();
                }
            });
            reply.addProperty("ok", true);
            reply.add("result", result);
        } catch (Gone gone) {
            throw gone;
        } catch (Eyes.Refused refused) {
            reply.addProperty("ok", false);
            reply.addProperty("error", refused.getMessage());
            Json.put(reply, "why", refused.why);
        } catch (Exception | LinkageError | AssertionError | StackOverflowError error) {
            Eyes.LOG.info("A command failed", error);
            reply.addProperty("ok", false);
            reply.addProperty("error", "the mod failed: " + error);
        } finally {
            Eyes.lastCommand = System.currentTimeMillis();
            (listens ? Eyes.WATCHING : Eyes.WORKING).decrementAndGet();
        }
        send(out, reply);
    }

    private static void send(BufferedWriter out, JsonObject line) throws IOException {
        out.write(line.toString());
        out.write('\n');
        out.flush();
    }

    void close() {
        try {
            socket.close();
            Files.deleteIfExists(file);
        } catch (IOException error) {
            Eyes.LOG.warn("Control port: {}", error.toString());
        }
    }
}
