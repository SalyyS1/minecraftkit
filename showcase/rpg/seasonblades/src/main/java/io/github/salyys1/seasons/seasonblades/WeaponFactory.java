package io.github.salyys1.seasons.seasonblades;

import io.github.salyys1.seasons.common.PluginKeys;
import io.github.salyys1.seasons.common.Season;
import io.github.salyys1.seasons.common.text.MessageManager;
import java.util.Arrays;
import java.util.List;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.attribute.Attribute;
import org.bukkit.attribute.AttributeModifier;
import org.bukkit.entity.Player;
import org.bukkit.inventory.EquipmentSlotGroup;
import org.bukkit.inventory.ItemFlag;
import org.bukkit.inventory.ItemStack;
import org.bukkit.persistence.PersistentDataType;

/**
 * Builds and recognises the season weapons.
 *
 * <p>The item is a blaze rod that wears the model of another item. A real trident or spear would start its own
 * right-click action and swallow the combo input; a blaze rod does nothing on either button.
 */
public final class WeaponFactory {
    /** What vanilla reports for a fully charged hit. Only used to read the charge back out of the event. */
    public static final double VANILLA_DAMAGE = 10;

    private static final double ATTACKS_PER_SECOND = 1.8;

    private WeaponFactory() {
    }

    public static ItemStack create(BladesConfig.BladeClass type, Player owner, MessageManager messages) {
        Season season = type.season();
        ItemStack item = ItemStack.of(Material.BLAZE_ROD);
        item.editMeta(meta -> {
            meta.setItemModel(type.model());
            meta.itemName(messages.get(owner, "weapon." + season.id() + ".name"));
            meta.lore(List.of(plain(messages.get(owner, "weapon." + season.id() + ".lore"))));
            meta.setMaxStackSize(1);
            meta.setUnbreakable(true);
            meta.setEnchantmentGlintOverride(false);
            meta.addItemFlags(ItemFlag.HIDE_ATTRIBUTES, ItemFlag.HIDE_UNBREAKABLE);
            // A player starts with 1 damage and 4 attacks per second; the modifiers are added to those.
            meta.addAttributeModifier(Attribute.ATTACK_DAMAGE, createModifier("damage", VANILLA_DAMAGE - 1));
            meta.addAttributeModifier(Attribute.ATTACK_SPEED, createModifier("speed", ATTACKS_PER_SECOND - 4));
            meta.getPersistentDataContainer().set(PluginKeys.WEAPON, PersistentDataType.STRING, season.id());
        });
        return item;
    }

    private static AttributeModifier createModifier(String name, double amount) {
        return new AttributeModifier(new NamespacedKey(PluginKeys.NAMESPACE, "blade_" + name), amount,
                AttributeModifier.Operation.ADD_NUMBER, EquipmentSlotGroup.MAINHAND);
    }

    private static Component plain(Component lore) {
        return lore.decorationIfAbsent(TextDecoration.ITALIC, TextDecoration.State.FALSE);
    }

    /** The season of a weapon, or null for any other item. */
    public static Season seasonOf(ItemStack item) {
        if (item == null || item.getType() != Material.BLAZE_ROD) {
            return null;
        }
        String id = item.getPersistentDataContainer().get(PluginKeys.WEAPON, PersistentDataType.STRING);
        return Arrays.stream(Season.values()).filter(season -> season.id().equals(id)).findFirst().orElse(null);
    }

    /** Swaps the player's season weapon for the one of their class, or adds it when they have none. */
    public static void give(Player player, ItemStack weapon) {
        ItemStack[] contents = player.getInventory().getContents();
        for (int slot = 0; slot < contents.length; slot++) {
            if (seasonOf(contents[slot]) != null) {
                player.getInventory().setItem(slot, weapon);
                return;
            }
        }
        player.getInventory().addItem(weapon).values()
                .forEach(rest -> player.getWorld().dropItem(player.getLocation(), rest));
    }
}
