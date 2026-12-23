package io.github.salyys1.seasons.common.mob;

import io.github.salyys1.seasons.common.PluginKeys;
import io.github.salyys1.seasons.common.fx.GroundWarnings;
import io.github.salyys1.seasons.common.task.TaskScheduler;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import net.kyori.adventure.text.Component;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.attribute.Attribute;
import org.bukkit.attribute.AttributeInstance;
import org.bukkit.entity.AbstractSkeleton;
import org.bukkit.entity.Entity;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Mob;
import org.bukkit.entity.Zombie;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.entity.EntityDeathEvent;
import org.bukkit.inventory.EntityEquipment;
import org.bukkit.inventory.EquipmentSlot;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.LeatherArmorMeta;
import org.bukkit.persistence.PersistentDataType;

/** Spawns custom mobs and owns them until they die or the plugin stops. They are never saved with the world. */
public final class MobSpawner implements Listener {
    private final TaskScheduler tasks;
    private final SlamAttack slam;
    private final Set<LivingEntity> live = ConcurrentHashMap.newKeySet();

    public MobSpawner(TaskScheduler tasks, GroundWarnings telegraphs) {
        this.tasks = tasks;
        this.slam = new SlamAttack(tasks, telegraphs);
    }

    public LivingEntity spawn(MobSpec spec, Component name, Location at) {
        Class<? extends Entity> type = Objects.requireNonNull(spec.type().getEntityClass());
        LivingEntity mob = (LivingEntity) at.getWorld().spawn(at, type, entity -> prepare((LivingEntity) entity, spec));
        live.add(mob);
        HealthBar.attach(tasks, mob, name);
        if (spec.slamRadius() > 0 && mob instanceof Mob attacker) {
            slam.attach(attacker, spec.slamRadius(), spec.damage() * 1.8);
        }
        return mob;
    }

    private static void prepare(LivingEntity mob, MobSpec spec) {
        mob.setPersistent(false);
        mob.setRemoveWhenFarAway(false);
        mob.setCanPickupItems(false);
        mob.getPersistentDataContainer().set(PluginKeys.MOB_ID, PersistentDataType.STRING, spec.id());
        mob.getPersistentDataContainer().set(PluginKeys.DEFENSE, PersistentDataType.DOUBLE, spec.defense());
        setAttribute(mob, Attribute.MAX_HEALTH, spec.health());
        setAttribute(mob, Attribute.ATTACK_DAMAGE, spec.damage());
        setAttribute(mob, Attribute.MOVEMENT_SPEED, spec.speed());
        setAttribute(mob, Attribute.SCALE, spec.scale());
        setAttribute(mob, Attribute.FOLLOW_RANGE, 32);
        mob.setHealth(spec.health());
        if (mob instanceof Zombie zombie) {
            zombie.setShouldBurnInDay(false);
            zombie.setAdult();
        } else if (mob instanceof AbstractSkeleton skeleton) {
            skeleton.setShouldBurnInDay(false);
        }
        EntityEquipment equipment = mob.getEquipment();
        if (equipment != null) {
            equip(equipment, spec);
        }
    }

    private static void equip(EntityEquipment equipment, MobSpec spec) {
        equipment.clear();
        if (spec.robe() != null) {
            equipment.setChestplate(dyeArmor(Material.LEATHER_CHESTPLATE, spec.robe()));
            equipment.setLeggings(dyeArmor(Material.LEATHER_LEGGINGS, spec.robe()));
            equipment.setBoots(dyeArmor(Material.LEATHER_BOOTS, spec.robe()));
        }
        spec.equipment().forEach((slot, material) ->
                equipment.setItem(slot == MobSpec.Slot.HEAD ? EquipmentSlot.HEAD : EquipmentSlot.HAND, ItemStack.of(material)));
    }

    public static ItemStack dyeArmor(Material leather, Color color) {
        ItemStack item = ItemStack.of(leather);
        item.editMeta(LeatherArmorMeta.class, meta -> meta.setColor(color));
        return item;
    }

    private static void setAttribute(LivingEntity mob, Attribute attribute, double value) {
        AttributeInstance instance = mob.getAttribute(attribute);
        if (instance != null) {
            instance.setBaseValue(value);
        }
    }

    /** The custom mob id, or null for any other entity. Works for mobs of both plugins. */
    public static String idOf(Entity entity) {
        return entity.getPersistentDataContainer().get(PluginKeys.MOB_ID, PersistentDataType.STRING);
    }

    /** Removes the health bars too: their own clean-up loop no longer runs once the plugin is disabled. */
    public void clear() {
        for (LivingEntity mob : live) {
            mob.getPassengers().forEach(Entity::remove);
            mob.remove();
        }
        live.clear();
    }

    @EventHandler
    public void onDeath(EntityDeathEvent event) {
        if (live.remove(event.getEntity())) {
            // Vanilla drops and experience orbs would turn a spawn command into a farm.
            event.getDrops().clear();
            event.setDroppedExp(0);
        }
    }
}
