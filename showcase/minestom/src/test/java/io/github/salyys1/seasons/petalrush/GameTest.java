package io.github.salyys1.seasons.petalrush;

import net.kyori.adventure.key.Key;
import net.minestom.server.coordinate.Pos;
import net.minestom.server.coordinate.Vec;
import net.minestom.server.dialog.Dialog;
import net.minestom.server.entity.Player;
import net.minestom.server.entity.PlayerHand;
import net.minestom.server.event.entity.EntityAttackEvent;
import net.minestom.server.event.player.PlayerCustomClickEvent;
import net.minestom.server.event.player.PlayerUseItemEvent;
import net.minestom.server.instance.InstanceContainer;
import net.minestom.server.instance.block.Block;
import net.minestom.server.network.packet.server.common.ClearDialogPacket;
import net.minestom.server.network.packet.server.common.ShowDialogPacket;
import net.minestom.server.network.packet.server.play.SetCooldownPacket;
import net.minestom.server.network.player.GameProfile;
import net.minestom.testing.Env;
import net.minestom.testing.EnvTest;
import net.minestom.testing.TestConnection;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.util.Properties;
import java.util.Random;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

/** The game on a real Minestom server without a network: Env ticks it as fast as it can. */
@EnvTest
class GameTest {
    private static Config config(int foxes) {
        Properties values = new Properties();
        values.setProperty("lobby-seconds", "5");
        values.setProperty("countdown-seconds", "4");
        values.setProperty("round-seconds", "20");
        values.setProperty("result-seconds", "4");
        values.setProperty("foxes", String.valueOf(foxes));
        return Config.read(values);
    }

    private static Game game(Env env, int foxes) throws IOException {
        InstanceContainer island = Island.load(env.process());
        return new Game(env.process(), island, config(foxes), new Random(7));
    }

    private static Player join(Env env, Game game, String name) {
        return env.createConnection(new GameProfile(UUID.randomUUID(), name)).connect(env.process().instance().getInstances().iterator().next(), Island.ARRIVAL);
    }

    private static void click(Env env, Player player, Key key) {
        env.process().eventHandler().call(new PlayerCustomClickEvent(player, key, null));
    }

    private static void until(Env env, Game game, Round.Phase phase) {
        for (int i = 0; i < 1000 && game.round().phase() != phase; i++) env.tick();
        assertEquals(phase, game.round().phase());
    }

    @Test
    void islandIsBuiltAndLit(Env env) throws IOException {
        InstanceContainer island = Island.load(env.process());
        assertTrue(island.getBlock(Island.ARRIVAL.sub(0, 1, 0)).isSolid(), "ground under the arrival");
        assertTrue(island.getBlock(Island.ARRIVAL).isAir());
        assertTrue(island.getSkyLight(0, 60, 38) > 10, "sky light above the plaza");
        assertEquals(Key.key("seasons:spring"), island.getBiome(0, 53, 0).key());
        var places = Island.places(island, 34);
        assertTrue(places.size() > 500, places.size() + " places");
        assertTrue(places.stream().allMatch(c -> island.getBlock(c.x(), c.y() - 1, c.z()).isSolid() && !island.getBlock(c.x(), c.y(), c.z()).isLiquid()));
        for (int x = -4; x <= 4; x++) for (int z = 0; z < 4; z++) assertTrue(places.contains(new Walk.Cell(x, 53, 38 + z)), "arrival " + x + " " + z);
        int signs = 0;
        for (int x = -72; x < 72; x++) for (int z = -72; z < 72; z++) for (int y = 40; y < 90; y++) {
            Block block = island.getBlock(x, y, z);
            if (!block.key().value().endsWith("_sign") || block.nbt() == null) continue;
            signs++;
            assertNull(block.handler(), "a handler would keep the text from the client");
        }
        System.out.println("places " + places.size() + ", signs with text " + signs);
    }

    @Test
    void welcomeDialogComesInTheLanguageOfThePlayer(Env env) throws IOException {
        Game game = game(env, 0);
        TestConnection connection = env.createConnection();
        var dialogs = connection.trackIncoming(ShowDialogPacket.class);
        connection.connect(env.process().instance().getInstances().iterator().next(), Island.ARRIVAL);
        dialogs.assertSingle(packet -> assertInstanceOf(Dialog.MultiAction.class, packet.dialog()));
        assertEquals(1, game.round().presentCount());
        var closed = connection.trackIncoming(ClearDialogPacket.class);
        click(env, env.process().connection().getOnlinePlayers().iterator().next(), Game.READY);
        closed.assertAny();
        assertEquals(Texts.VI, Texts.of(java.util.Locale.forLanguageTag("vi-VN")));
    }

    @Test
    void aWholeRound(Env env) throws IOException {
        Game game = game(env, 1);
        Player ann = join(env, game, "Ann"), bo = join(env, game, "Bo");
        click(env, ann, Key.key("petalrush:something_else"));
        assertEquals(0, game.round().readyCount());
        click(env, ann, Game.READY);
        click(env, ann, Game.READY);
        assertEquals(1, game.round().readyCount());
        click(env, bo, Game.READY);
        until(env, game, Round.Phase.PLAYING);
        assertEquals(1, game.foxes().size());
        assertEquals(10 + 3 * 2 + 2, game.blossoms().size());

        for (int i = 0; i < 15; i++) env.tick();
        Blossom blossom = game.blossoms().getFirst();
        int before = game.round().score(ann.getUuid());
        ann.teleport(blossom.getPosition()).join();
        env.tick();
        assertTrue(game.round().score(ann.getUuid()) > before, "walking onto a blossom counts");
        assertTrue(blossom.isRemoved());
        assertTrue(game.blossoms().size() >= 18, "a new one grows");

        int had = game.round().score(ann.getUuid());
        env.process().eventHandler().call(new EntityAttackEvent(bo, ann));
        assertEquals(had - Math.min(3, had), game.round().score(ann.getUuid()));

        until(env, game, Round.Phase.RESULT);
        assertTrue(game.blossoms().isEmpty() && game.foxes().isEmpty());
        until(env, game, Round.Phase.LOBBY);
        assertTrue(game.round().waiting(), "the next round starts from the beginning");
    }

    @Test
    void theFanHasACooldownOnTheServer(Env env) throws IOException {
        game(env, 0);
        TestConnection connection = env.createConnection();
        Player player = connection.connect(env.process().instance().getInstances().iterator().next(), Island.ARRIVAL);
        var cooldowns = connection.trackIncoming(SetCooldownPacket.class);
        for (int i = 0; i < 3; i++) env.process().eventHandler().call(new PlayerUseItemEvent(player, PlayerHand.MAIN, player.getItemInMainHand(), 0));
        cooldowns.assertCount(1);
        assertTrue(player.getVelocity().length() > 10);
    }

    @Test
    void aFallCostsBlossomsAndBringsThePlayerBack(Env env) throws IOException {
        Game game = game(env, 0);
        Player ann = join(env, game, "Ann");
        click(env, ann, Game.READY);
        until(env, game, Round.Phase.PLAYING);
        game.round().collect(ann.getUuid(), 10);
        ann.teleport(new Pos(0, 5, 0)).join();
        env.tick();
        env.tick();
        assertTrue(ann.getPosition().distance(Island.ARRIVAL) < 7);
        assertEquals(7, game.round().score(ann.getUuid()));
    }

    @Test
    void whoLeavesIsForgotten(Env env) throws IOException {
        Game game = game(env, 0);
        Player ann = join(env, game, "Ann");
        click(env, ann, Game.READY);
        until(env, game, Round.Phase.PLAYING);
        ann.remove();
        game.leave(ann);
        env.tick();
        assertEquals(Round.Phase.LOBBY, game.round().phase());
        assertEquals(0, game.round().presentCount());
        assertTrue(game.blossoms().isEmpty());
    }

    @Test
    void theFoxFindsBlossoms(Env env) throws IOException {
        Game game = game(env, 1);
        Player ann = join(env, game, "Ann");
        click(env, ann, Game.READY);
        until(env, game, Round.Phase.PLAYING);
        Fox fox = game.foxes().getFirst();
        Pos from = fox.getPosition();
        int dropped = 0;
        for (int i = 0; i < 380 && dropped == 0; i++) {
            env.tick();
            try {
                Thread.sleep(2);            // the path is computed on another thread
            } catch (InterruptedException e) {
                throw new AssertionError(e);
            }
            if (i % 60 == 59) dropped = fox.hit(Vec.ZERO);
        }
        assertTrue(fox.getPosition().distance(from) > 2, "the fox runs");
        assertTrue(dropped > 0, "it ate and drops some when hit");
    }
}
