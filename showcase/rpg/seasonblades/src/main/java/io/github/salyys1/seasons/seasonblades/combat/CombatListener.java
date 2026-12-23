package io.github.salyys1.seasons.seasonblades.combat;

import io.github.salyys1.seasons.common.Season;
import io.github.salyys1.seasons.common.fx.SlashEffects;
import io.github.salyys1.seasons.common.mob.MobSpawner;
import io.github.salyys1.seasons.common.mob.MobSpec;
import io.github.salyys1.seasons.seasonblades.BladesConfig;
import io.github.salyys1.seasons.seasonblades.Fighter;
import io.github.salyys1.seasons.seasonblades.FighterManager;
import io.github.salyys1.seasons.seasonblades.WeaponFactory;
import io.github.salyys1.seasons.seasonblades.skill.SkillCaster;
import java.util.concurrent.ThreadLocalRandom;
import net.kyori.adventure.key.Key;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.damage.DamageType;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.Action;
import org.bukkit.event.entity.EntityDamageByEntityEvent;
import org.bukkit.event.entity.EntityDeathEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.inventory.EquipmentSlot;

/** Turns Bukkit events into fighting: clicks become combos, weapon swings use our formula, kills give experience. */
public final class CombatListener implements Listener {
    private static final Key KILL = Key.key("seasonblades", "kill");

    private final BladesConfig config;
    private final FighterManager fighters;
    private final CombatManager combat;
    private final SkillCaster caster;
    private final SlashEffects slashes;

    public CombatListener(BladesConfig config, FighterManager fighters, CombatManager combat, SkillCaster caster, SlashEffects slashes) {
        this.config = config;
        this.fighters = fighters;
        this.combat = combat;
        this.caster = caster;
        this.slashes = slashes;
    }

    /** Not ignoring cancelled events: a click into the air is "cancelled" from the start because there is no block. */
    @EventHandler
    public void onClick(PlayerInteractEvent event) {
        if (event.getHand() != EquipmentSlot.HAND || event.getAction() == Action.PHYSICAL) {
            return;
        }
        Player player = event.getPlayer();
        if (WeaponFactory.seasonOf(event.getItem()) == null) {
            return;
        }
        boolean left = event.getAction().isLeftClick();
        if (!left) {
            event.setCancelled(true);
        }
        caster.click(player, left ? 'L' : 'R', event.getClickedBlock() != null);
    }

    @EventHandler(priority = EventPriority.HIGH, ignoreCancelled = true)
    public void onMelee(EntityDamageByEntityEvent event) {
        if (!(event.getDamager() instanceof Player player) || !(event.getEntity() instanceof LivingEntity target)
                || event.getDamageSource().getDamageType() != DamageType.PLAYER_ATTACK) {
            return;
        }
        Season season = WeaponFactory.seasonOf(player.getInventory().getItemInMainHand());
        Fighter fighter = fighters.getFighter(player);
        if (season == null || fighter == null || fighter.getProfile().season() != season) {
            return;
        }
        caster.click(player, 'L', true);
        // Vanilla already scaled its own number by the attack charge. Reuse that share, not the number.
        double charge = Math.min(1, event.getDamage() / WeaponFactory.VANILLA_DAMAGE);
        boolean critical = charge > 0.9 && combat.rollCritical(fighter);
        double amount = combat.getDamage(fighter, target, config.classes().get(season).meleePower() * charge, critical);
        event.setDamage(amount);
        combat.showHit(target, amount, critical, CombatManager.Impact.LIGHT);
        if (charge > 0.9) {
            fighter.addMana(config.mana().perMeleeHit());
            swing(player, season);
        }
    }

    private void swing(Player player, Season season) {
        Location chest = player.getLocation().add(0, 1.1, 0);
        double tilt = ThreadLocalRandom.current().nextBoolean() ? 25 : -25;
        slashes.drawArc(chest, player.getLocation().getDirection(), 2.1, 110, tilt, core(season), Material.WHITE_CONCRETE);
    }

    private static Material core(Season season) {
        return switch (season) {
            case SPRING -> Material.PINK_CONCRETE;
            case SUMMER -> Material.CYAN_CONCRETE;
            case AUTUMN -> Material.ORANGE_CONCRETE;
            case WINTER -> Material.LIGHT_BLUE_CONCRETE;
        };
    }

    @EventHandler
    public void onKill(EntityDeathEvent event) {
        Player killer = event.getEntity().getKiller();
        String id = MobSpawner.idOf(event.getEntity());
        MobSpec spec = id == null ? null : config.mobs().get(id);
        if (killer != null && spec != null) {
            fighters.addExperience(killer, spec.experience(), KILL);
        }
    }
}
