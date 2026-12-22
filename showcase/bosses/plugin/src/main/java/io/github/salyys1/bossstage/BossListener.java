package io.github.salyys1.bossstage;

import java.util.EnumSet;
import java.util.Set;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.entity.EntityDamageEvent;
import org.bukkit.event.entity.EntityDamageEvent.DamageCause;

/** Sends damage on the hidden golem to its fight. */
final class BossListener implements Listener {
    /** Terrain never wears a boss down. */
    private static final Set<DamageCause> IGNORED = EnumSet.of(DamageCause.FALL, DamageCause.SUFFOCATION, DamageCause.DROWNING,
            DamageCause.CRAMMING, DamageCause.CONTACT, DamageCause.HOT_FLOOR, DamageCause.LAVA, DamageCause.FIRE, DamageCause.FALLING_BLOCK);

    private final Stage stage;

    BossListener(Stage stage) {
        this.stage = stage;
    }

    @EventHandler(priority = EventPriority.HIGHEST, ignoreCancelled = true)
    void onDamage(EntityDamageEvent event) {
        stage.byEntity(event.getEntity().getUniqueId()).ifPresent(fight -> {
            if (fight.invulnerable() || IGNORED.contains(event.getCause())) {
                event.setCancelled(true);
                return;
            }
            Player attacker = event.getDamageSource().getCausingEntity() instanceof Player player ? player : null;
            fight.hurt(event.getFinalDamage(), attacker);
            event.setDamage(0);
        });
    }
}
