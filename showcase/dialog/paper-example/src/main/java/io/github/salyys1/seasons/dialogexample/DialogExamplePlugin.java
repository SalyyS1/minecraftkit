package io.github.salyys1.seasons.dialogexample;

import io.papermc.paper.connection.PlayerGameConnection;
import io.papermc.paper.dialog.DialogResponseView;
import io.papermc.paper.event.player.PlayerCustomClickEvent;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.regex.Pattern;
import net.kyori.adventure.key.Key;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.attribute.Attribute;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.event.player.PlayerResourcePackStatusEvent;
import org.bukkit.plugin.java.JavaPlugin;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;

/** A skinned form with free text for players without any permission: open, receive, check, apply, answer. */
public final class DialogExamplePlugin extends JavaPlugin implements Listener {
    private static final Key SAVE = Key.key("garden", "save");
    private static final Key CANCEL = Key.key("garden", "cancel");
    private static final Pattern NAME = Pattern.compile("[\\p{L}\\p{N} ]{3,16}");
    /** Players we really showed the form to. Anyone can send the packet, so unasked answers are dropped. */
    private final Set<UUID> open = new HashSet<>();
    private SkinnedPage form;
    private SkinnedPage answer;

    @Override
    public void onEnable() {
        form = SkinnedPage.load(this, "form");
        answer = SkinnedPage.load(this, "answer");
        getServer().getPluginManager().registerEvents(this, this);
    }

    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (sender instanceof Player player) {
            open.add(player.getUniqueId());
            player.showDialog(form.with(Map.of()));
        }
        return true;
    }

    @EventHandler
    public void onClick(PlayerCustomClickEvent event) {
        if (!(event.getCommonConnection() instanceof PlayerGameConnection connection)) {
            return;
        }
        Player player = connection.getPlayer();
        if (event.getIdentifier().equals(CANCEL)) {
            open.remove(player.getUniqueId());
            player.closeDialog();
        } else if (event.getIdentifier().equals(SAVE) && open.remove(player.getUniqueId())) {
            save(player, event.getDialogResponseView());
        }
    }

    private void save(Player player, DialogResponseView view) {
        String name = view == null ? null : view.getText("name");
        Float height = view == null ? null : view.getFloat("height");
        if (name == null || !NAME.matcher(name.strip()).matches() || height == null || !(height >= 0.8f && height <= 1.2f)) {
            player.showDialog(answer.with(Map.of("message", "That name does not work.", "name", "3 to 16 letters, digits or spaces")));
            return;
        }
        player.displayName(Component.text(name.strip(), TextColor.color(0xF29BB2))); // plain text component: no formatting codes, no tags
        player.getAttribute(Attribute.SCALE).setBaseValue(height);
        if (Boolean.TRUE.equals(view.getBoolean("glow"))) {
            player.addPotionEffect(new PotionEffect(PotionEffectType.GLOWING, 100, 0));
        }
        getLogger().info("Saved garden name for " + player.getName() + ": " + name.strip() + ", height " + height);
        player.showDialog(answer.with(Map.of("message", "The gate now says:", "name", name.strip())));
    }

    /** Not needed for the look: the client falls back by itself. Useful to tell a player why the menus look plain. */
    @EventHandler
    public void onPack(PlayerResourcePackStatusEvent event) {
        switch (event.getStatus()) {
            case DECLINED, FAILED_DOWNLOAD, FAILED_RELOAD, INVALID_URL ->
                event.getPlayer().sendMessage(Component.text("Menus use the plain look. Allow the server resource pack to see the painted one."));
            default -> { }
        }
    }

    @EventHandler
    public void onQuit(PlayerQuitEvent event) {
        open.remove(event.getPlayer().getUniqueId());
    }
}
