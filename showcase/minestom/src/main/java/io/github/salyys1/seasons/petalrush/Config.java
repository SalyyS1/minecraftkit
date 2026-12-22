package io.github.salyys1.seasons.petalrush;

import java.io.IOException;
import java.io.Reader;
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

/** petal-rush.properties, written with explanations at the first start. */
record Config(String address, int port, Login login, String velocitySecret, int maxPlayers, Round.Times times, int foxes, int radius,
              boolean packs, String packAddress, int packPort) {

    enum Login {MOJANG, VELOCITY, OFFLINE}

    static final String DEFAULTS = """
            # Petal Rush. Restart the server after a change.

            # 127.0.0.1 = only this computer can join. 0.0.0.0 = everybody who can reach this machine.
            address=127.0.0.1
            port=25565

            # mojang   = real Minecraft accounts, checked with Mojang
            # velocity = behind a Velocity proxy with modern forwarding; put its secret below and let only the proxy reach the port
            # offline  = no check, anybody can use any name; for tests on your own computer
            login=mojang
            velocity-secret=

            # 1 to 24. The game is made for 1 to 8.
            max-players=8

            # Seconds
            lobby-seconds=30
            countdown-seconds=6
            round-seconds=90
            result-seconds=12

            # Foxes that steal blossoms, 0 to 4
            foxes=1
            # How far from the start blossoms may land, in blocks
            radius=34

            # The server sends its three resource packs itself. Players fetch them from pack-address, so when friends play over the
            # network, write the address they join with here and open this port too.
            packs=true
            pack-address=127.0.0.1
            pack-port=25566
            """;

    static Config load(Path file) throws IOException {
        if (Files.notExists(file)) Files.writeString(file, DEFAULTS);
        Properties values = new Properties();
        try (Reader reader = Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
            values.load(reader);
        }
        return read(values);
    }

    static Config read(Properties values) {
        Login login = switch (text(values, "login", "mojang").toLowerCase()) {
            case "mojang" -> Login.MOJANG;
            case "velocity" -> Login.VELOCITY;
            case "offline" -> Login.OFFLINE;
            default -> throw new IllegalArgumentException("login must be mojang, velocity or offline");
        };
        String secret = text(values, "velocity-secret", "");
        if (login == Login.VELOCITY && secret.isEmpty()) throw new IllegalArgumentException("login=velocity needs the velocity-secret of the proxy");
        return new Config(text(values, "address", "127.0.0.1"), number(values, "port", 25565, 1, 65535), login, secret,
                number(values, "max-players", 8, 1, 24),
                new Round.Times(number(values, "lobby-seconds", 30, 1, 600), number(values, "countdown-seconds", 6, 4, 60),
                        number(values, "round-seconds", 90, 10, 1800), number(values, "result-seconds", 12, 4, 120)),
                number(values, "foxes", 1, 0, 4), number(values, "radius", 34, 10, 60),
                Boolean.parseBoolean(text(values, "packs", "true")), text(values, "pack-address", "127.0.0.1"), number(values, "pack-port", 25566, 1, 65535));
    }

    /** Without a login check, a port that others can reach lets anybody play under any name. */
    boolean openWithoutLogin() {
        try {
            return login == Login.OFFLINE && !InetAddress.getByName(address).isLoopbackAddress();
        } catch (UnknownHostException e) {
            return true;
        }
    }

    private static String text(Properties values, String key, String otherwise) {
        return values.getProperty(key, otherwise).trim();
    }

    private static int number(Properties values, String key, int otherwise, int min, int max) {
        String text = text(values, key, "");
        try {
            int value = text.isEmpty() ? otherwise : Integer.parseInt(text);
            if (value >= min && value <= max) return value;
        } catch (NumberFormatException e) {
            // the message below says what is expected
        }
        throw new IllegalArgumentException(key + "=" + text + " does not work; use a number from " + min + " to " + max);
    }
}
