package io.github.salyys1.seasons.seasonquests.world;

import io.github.salyys1.seasons.common.Keys;
import io.github.salyys1.seasons.common.mob.Mobs;
import io.github.salyys1.seasons.common.task.Tasks;
import io.github.salyys1.seasons.common.text.Messages;
import io.github.salyys1.seasons.seasonquests.player.Journal;
import io.github.salyys1.seasons.seasonquests.player.Journals;
import io.github.salyys1.seasons.seasonquests.quest.QuestBook;
import io.github.salyys1.seasons.seasonquests.quest.QuestLog.Status;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.entity.Display;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Mannequin;
import org.bukkit.entity.Player;
import org.bukkit.entity.TextDisplay;
import org.bukkit.inventory.EntityEquipment;
import org.bukkit.inventory.ItemStack;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.plugin.Plugin;
import org.bukkit.util.Transformation;
import org.bukkit.util.Vector;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/**
 * The quest givers. Each one is a vanilla mannequin plus two floating marks, "!" and "?", of which every player sees
 * the one that fits their own quests. Nothing is saved with the world: {@link #tick()} puts back whatever is missing.
 */
public final class Npcs {
    public static final int PERIOD_TICKS = 10;

    private static final double LOOK_RANGE = 7;
    private static final double MARK_RANGE = 40;

    private record Npc(Mannequin body, TextDisplay offer, TextDisplay ready) {
        void remove() {
            List.of(body, offer, ready).forEach(Entity::remove);
        }
    }

    private final Plugin plugin;
    private final Tasks tasks;
    private final Map<String, NpcSpec> specs;
    private final Places places;
    private final QuestBook book;
    private final Journals journals;
    private final Messages messages;
    private final Map<String, Npc> spawned = new ConcurrentHashMap<>();

    public Npcs(
            Plugin plugin, Tasks tasks, Map<String, NpcSpec> specs, Places places, QuestBook book, Journals journals,
            Messages messages) {
        this.plugin = plugin;
        this.tasks = tasks;
        this.specs = specs;
        this.places = places;
        this.book = book;
        this.journals = journals;
        this.messages = messages;
    }

    public void tick() {
        for (NpcSpec spec : specs.values()) {
            Location home = places.get(Places.npc(spec.id()));
            if (home != null && home.isChunkLoaded()) {
                tasks.later(home, 1, () -> tick(spec, home));
            }
        }
    }

    private void tick(NpcSpec spec, Location home) {
        Npc npc = spawned.get(spec.id());
        if (npc == null || !npc.body().isValid() || !npc.offer().isValid() || !npc.ready().isValid()) {
            removeNow(spec.id());
            npc = spawn(spec, home);
            spawned.put(spec.id(), npc);
        }
        lookAtNearest(npc.body(), home);
        for (Player player : home.getNearbyPlayers(MARK_RANGE)) {
            Journal journal = journals.of(player);
            boolean ready = journal != null && has(journal, spec.id(), Status.READY);
            show(player, npc.ready(), ready);
            show(player, npc.offer(), !ready && journal != null && has(journal, spec.id(), Status.AVAILABLE));
        }
    }

    private boolean has(Journal journal, String npc, Status status) {
        return book.from(npc).stream().anyMatch(quest -> journal.log().status(quest) == status);
    }

    private void show(Player player, Entity mark, boolean visible) {
        if (visible) {
            player.showEntity(plugin, mark);
        } else {
            player.hideEntity(plugin, mark);
        }
    }

    private static void lookAtNearest(Mannequin body, Location home) {
        Location direction = home.clone();
        home.getNearbyPlayers(LOOK_RANGE).stream()
                .min((a, b) -> Double.compare(a.getLocation().distanceSquared(home), b.getLocation().distanceSquared(home)))
                .ifPresent(player -> {
                    Vector towards = player.getEyeLocation().subtract(body.getEyeLocation()).toVector();
                    if (towards.lengthSquared() > 0.01) {
                        direction.setDirection(towards);
                    }
                });
        body.setRotation(direction.getYaw(), direction.getPitch());
    }

    private Npc spawn(NpcSpec spec, Location home) {
        Mannequin body = home.getWorld().spawn(home, Mannequin.class, mannequin -> {
            mannequin.setPersistent(false);
            mannequin.setInvulnerable(true);
            mannequin.setImmovable(true);
            mannequin.setSilent(true);
            mannequin.setGravity(false);
            // Without this the client prints "NPC" below the name.
            mannequin.setDescription(null);
            mannequin.customName(messages.shared("npc." + spec.id() + ".name"));
            mannequin.setCustomNameVisible(true);
            mannequin.getPersistentDataContainer().set(Keys.NPC, PersistentDataType.STRING, spec.id());
            dress(mannequin.getEquipment(), spec);
        });
        return new Npc(body, mark(home, "!", 0xF2B134), mark(home, "?", 0x7FB069));
    }

    private static void dress(EntityEquipment equipment, NpcSpec spec) {
        equipment.setChestplate(Mobs.dyed(Material.LEATHER_CHESTPLATE, spec.season().primary()));
        equipment.setLeggings(Mobs.dyed(Material.LEATHER_LEGGINGS, spec.season().accent()));
        equipment.setBoots(Mobs.dyed(Material.LEATHER_BOOTS, spec.season().primary()));
        equipment.setItemInMainHand(ItemStack.of(spec.hand()));
        if (spec.hat() != null) {
            equipment.setHelmet(ItemStack.of(spec.hat()));
        }
    }

    private static TextDisplay mark(Location home, String symbol, int color) {
        return home.getWorld().spawn(home.clone().add(0, 2.45, 0), TextDisplay.class, display -> {
            display.setPersistent(false);
            display.setVisibleByDefault(false);
            display.text(Component.text(symbol, TextColor.color(color)));
            display.setBillboard(Display.Billboard.CENTER);
            display.setBackgroundColor(Color.fromARGB(0));
            display.setShadowed(true);
            display.setBrightness(new Display.Brightness(15, 15));
            display.setTransformation(new Transformation(
                    new Vector3f(), new Quaternionf(), new Vector3f(2.6f), new Quaternionf()));
        });
    }

    /** Lets the next tick build this NPC again, for example at a new place. */
    public void removeNow(String id) {
        Npc npc = spawned.remove(id);
        if (npc != null) {
            npc.remove();
        }
    }

    public void clear() {
        spawned.values().forEach(Npc::remove);
        spawned.clear();
    }

    /** The NPC id of an entity, or null. */
    public static String idOf(Entity entity) {
        return entity.getPersistentDataContainer().get(Keys.NPC, PersistentDataType.STRING);
    }
}
