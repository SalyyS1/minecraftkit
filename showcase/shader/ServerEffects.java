import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import net.kyori.adventure.bossbar.BossBar;
import net.kyori.adventure.key.Key;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.JoinConfiguration;
import net.kyori.adventure.text.format.ShadowColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.title.Title;
import net.kyori.adventure.util.Ticks;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Display;
import org.bukkit.entity.Player;
import org.bukkit.entity.TextDisplay;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.entity.EntityDamageByEntityEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.plugin.java.JavaPlugin;
import org.bukkit.util.Transformation;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/**
 * How a Paper 1.21.11 plugin drives the Server Effects pack. One file, no libraries.
 * /sfx mood | hud | slam | shake | freeze | wipe | off
 * Characters and colours come from `core_shader_kit.py commands PACK`.
 */
public final class ServerEffects extends JavaPlugin implements Listener {
    private static final Key FONT = Key.key("mck", "hud");
    private static final String FREEZE = "\uE922", WIPE = "\uE926", HURT = "\uE928", CIRCLE = "\uE940", SHOCKWAVE = "\uE943", HEALTH = "\uE960", MANA = "\uE961", DASH = "\uE980", BLOOD_SKY = "\uE950";
    private final Map<UUID, BossBar> moods = new HashMap<>();
    private final Map<UUID, TextDisplay> skies = new HashMap<>();
    private final Map<UUID, Double> ghosts = new HashMap<>();
    private final List<UUID> hud = new ArrayList<>();

    @Override public void onEnable() {
        getServer().getPluginManager().registerEvents(this, this);
        getServer().getScheduler().runTaskTimer(this, () -> hud.forEach(id -> { Player p = getServer().getPlayer(id); if (p != null) drawHud(p); }), 1, 2);
        getServer().getScheduler().runTaskTimer(this, () -> skies.forEach((id, sky) -> { Player p = getServer().getPlayer(id); if (p != null) sky.teleportAsync(p.getLocation()); }), 20, 20);
    }

    // --- the four building blocks -------------------------------------------------------------------

    /** Invisible characters that move the next letter by some pixels, also to the left. */
    static String space(int pixels) {
        StringBuilder out = new StringBuilder();
        for (int i = 9; i >= 0; i--) if ((Math.abs(pixels) >> i & 1) == 1) out.append((char) ((pixels < 0 ? 0xE901 : 0xE911) + i));
        return out.toString();
    }

    /** A placed glyph (picture, gauge, overlay). advance = glyph width + 1, so the glyph takes no room in its line. */
    static Component glyph(String glyph, int rgb, int advance) {
        return Component.text(glyph + space(-advance)).font(FONT).color(TextColor.color(rgb)).shadowColor(ShadowColor.shadowColor(0));
    }

    /** Two looks in one component: only the pack knows the key, so the client of a player without it shows the plain one. */
    static Component either(Component skin, Component plain) {
        return Component.translatable("mck.skin", "%2$s", skin, plain);
    }

    /** #VVGG00: fill and ghost, both 0..1. */
    static int gauge(double fill, double ghost) {
        int v = (int) Math.round(Math.clamp(fill, 0, 1) * 255), g = (int) Math.round(Math.clamp(ghost, 0, 1) * 255);
        return v << 16 | Math.max(v, g) << 8;
    }

    /** Full-screen overlay as a title: the fade times are the animation, the client does the rest. */
    static void overlay(Player player, String glyph, int rgb, String plain, int in, int stay, int out) {
        player.showTitle(Title.title(either(glyph(glyph, rgb, 11), Component.text(plain)), Component.empty(),
                Title.Times.times(Ticks.duration(in), Ticks.duration(stay), Ticks.duration(out))));
    }

    // --- effects made of them ------------------------------------------------------------------------

    /** Health, mana and a cooldown dial in one action bar line. Everybody sees only their own. */
    private void drawHud(Player player) {
        double health = player.getHealth() / player.getMaxHealth();
        double ghost = Math.max(health, ghosts.getOrDefault(player.getUniqueId(), health) - 0.012);   // slides down after a hit
        ghosts.put(player.getUniqueId(), ghost);
        double dash = getServer().getCurrentTick() % 100 / 100.0;
        Component skin = Component.join(JoinConfiguration.noSeparators(),
                glyph(HEALTH, gauge(health, ghost), 93), glyph(MANA, gauge(0.7, 0), 77), glyph(DASH, gauge(dash, 0), 25));
        player.sendActionBar(either(skin, Component.text("Health " + Math.round(health * 100) + " %   Mana 70 %")));
    }

    @Override public void onDisable() { skies.values().forEach(TextDisplay::remove); }

    /** Red light and red fog (boss bar flags) and a painted sky (a display that only this player sees). White bars are hidden by the pack. */
    private void mood(Player player, boolean on) {
        BossBar bar = moods.remove(player.getUniqueId());
        if (bar != null) player.hideBossBar(bar);
        TextDisplay old = skies.remove(player.getUniqueId());
        if (old != null) { play(old, -128, 40); getServer().getScheduler().runTaskLater(this, old::remove, 42); }
        if (!on) return;
        bar = BossBar.bossBar(Component.empty(), 0f, BossBar.Color.WHITE, BossBar.Overlay.PROGRESS);
        bar.addFlags(BossBar.Flag.DARKEN_SCREEN, BossBar.Flag.CREATE_WORLD_FOG);
        player.showBossBar(bar);
        moods.put(player.getUniqueId(), bar);
        TextDisplay sky = player.getWorld().spawn(player.getLocation(), TextDisplay.class, d -> {
            look(d, BLOOD_SKY, 0xFFFFFF);
            d.setVisibleByDefault(false);
            d.setViewRange(50);
        });
        player.showEntity(this, sky);
        skies.put(player.getUniqueId(), sky);
        getServer().getScheduler().runTaskLater(this, () -> play(sky, -1, 40), 2);
    }

    /** What every shader display has in common. The opacity is its clock, from -128 (start) to -1 (end). */
    private static void look(TextDisplay d, String glyph, int rgb) {
        d.text(Component.text(space(-1) + glyph).font(FONT).color(TextColor.color(rgb)).shadowColor(ShadowColor.shadowColor(0)));
        d.setBackgroundColor(Color.fromARGB(0));
        d.setLineWidth(4000);
        d.setTextOpacity((byte) -128);
        d.setBrightness(new Display.Brightness(15, 15));
        d.setPersistent(false);
    }

    /** Let the client run the clock. Call it two ticks after spawning, or the client never sees the start. */
    private static void play(TextDisplay d, int opacity, int ticks) {
        d.setInterpolationDelay(0);
        d.setInterpolationDuration(ticks);
        d.setTextOpacity((byte) opacity);
    }

    /** A flat effect on the ground. The client moves the opacity from -128 to -1, and the shader uses it as a clock. */
    private void ground(Location at, String glyph, int rgb, float radius, int ticks, Runnable then) {
        Location flat = at.clone();
        flat.setPitch(0);
        TextDisplay display = at.getWorld().spawn(flat.add(0, 0.03, 0), TextDisplay.class, d -> {
            look(d, glyph, rgb);
            d.setTransformation(new Transformation(new Vector3f(), new Quaternionf().rotateX((float) -Math.PI / 2), new Vector3f(radius * 2), new Quaternionf()));
        });
        getServer().getScheduler().runTaskLater(this, () -> play(display, -1, ticks), 2);
        getServer().getScheduler().runTaskLater(this, () -> { display.remove(); if (then != null) then.run(); }, ticks + 3);
    }

    private void slam(Location at) {
        ground(at, CIRCLE, 0xFF5A3C, 5, 35, () -> {
            ground(at, SHOCKWAVE, 0xFFD9A0, 8, 14, null);
            at.getNearbyPlayers(16).forEach(this::shake);
        });
    }

    /** Screen shake without a shader: the vanilla hurt tilt. It respects the player's Damage Tilt option. */
    private void shake(Player player) {
        for (int i = 0; i < 3; i++) getServer().getScheduler().runTaskLater(this, () -> player.sendHurtAnimation((float) (Math.random() * 360)), i * 4L);
    }

    /** Arc on the screen towards the attacker. */
    @EventHandler public void onHit(EntityDamageByEntityEvent event) {
        if (!(event.getEntity() instanceof Player player)) return;
        Location from = event.getDamager().getLocation(), me = player.getLocation();
        double angle = Math.toDegrees(Math.atan2(me.getX() - from.getX(), from.getZ() - me.getZ())) - me.getYaw();   // 0 front, 90 right
        overlay(player, HURT, 0xFF0000 | ((int) Math.round(angle / 360 * 256) & 255) << 8, "!", 2, 8, 10);
    }

    @EventHandler public void onQuit(PlayerQuitEvent event) {
        UUID id = event.getPlayer().getUniqueId();
        hud.remove(id);
        moods.remove(id);
        ghosts.remove(id);
        TextDisplay sky = skies.remove(id);
        if (sky != null) sky.remove();
    }

    @Override public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (!(sender instanceof Player player) || args.length != 1) return false;
        switch (args[0]) {
            case "mood" -> mood(player, !moods.containsKey(player.getUniqueId()));
            case "hud" -> { if (!hud.remove(player.getUniqueId())) hud.add(player.getUniqueId()); }
            case "slam" -> slam(player.getLocation().add(player.getLocation().getDirection().setY(0).normalize().multiply(7)));
            case "shake" -> shake(player);
            case "freeze" -> overlay(player, FREEZE, 0xC00000, "You are freezing!", 15, 60, 20);
            case "wipe" -> overlay(player, WIPE, 0xF29BB2, "", 25, 10, 25);
            case "off" -> { mood(player, false); hud.remove(player.getUniqueId()); player.clearTitle(); }
            default -> { return false; }
        }
        return true;
    }
}
