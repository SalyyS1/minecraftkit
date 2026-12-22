package io.github.salyys1.seasons.petalrush;

import net.kyori.adventure.text.Component;
import net.minestom.server.component.DataComponents;
import net.minestom.server.coordinate.Pos;
import net.minestom.server.coordinate.Vec;
import net.minestom.server.entity.Entity;
import net.minestom.server.entity.EntityType;
import net.minestom.server.entity.metadata.display.ItemDisplayMeta;
import net.minestom.server.item.ItemStack;
import net.minestom.server.item.Material;
import net.minestom.server.item.component.CustomModelData;
import net.minestom.server.color.Color;

import java.util.List;

/** A blossom that floats above the ground and turns. The client does the turning; the server sends one new angle per second. */
final class Blossom extends Entity {
    static final int GOLDEN = 5;
    private static final int TURN = 20;

    private final int worth;
    private int age;

    Blossom(int worth, boolean packs) {
        super(EntityType.ITEM_DISPLAY);
        this.worth = worth;
        setNoGravity(true);
        editEntityMeta(ItemDisplayMeta.class, meta -> {
            meta.setItemStack(item(worth, packs));
            meta.setScale(new Vec(worth == GOLDEN ? 1.1 : 0.8));
            meta.setTranslation(new Vec(0, 0.6, 0));
            meta.setBrightness(15, 15);
            meta.setShadowRadius(0.35f);
            meta.setTransformationInterpolationDuration(TURN);
            if (worth == GOLDEN) meta.setGlowColorOverride(0xF2B134);
        });
        if (worth == GOLDEN) setGlowing(true);
    }

    /** With an item_model the client needs the pack, or it shows a purple cube. So without packs these are vanilla items. */
    private static ItemStack item(int worth, boolean packs) {
        if (!packs) return ItemStack.of(worth == GOLDEN ? Material.SUNFLOWER : Material.PINK_PETALS);
        if (worth != GOLDEN) return ItemStack.of(Material.PAPER).with(DataComponents.ITEM_MODEL, "petalrush:blossom");
        return ItemStack.of(Material.PAPER).with(DataComponents.ITEM_MODEL, "seasons:fx_petal_coin")
                .with(DataComponents.CUSTOM_MODEL_DATA, new CustomModelData(List.of(), List.of(), List.of(), List.of(Color.WHITE)));
    }

    int worth() {
        return worth;
    }

    /** A blossom that was just shaken loose cannot be taken in the same moment. */
    boolean ripe() {
        return age > 10;
    }

    boolean within(Pos feet, double reach) {
        Pos at = getPosition();
        double dx = at.x() - feet.x(), dz = at.z() - feet.z();
        return dx * dx + dz * dz < reach * reach && Math.abs(at.y() - feet.y()) < 2;
    }

    @Override
    public void update(long time) {
        if (age++ % TURN == 0) {
            double half = Math.toRadians(age / TURN * 120 % 360) / 2;
            editEntityMeta(ItemDisplayMeta.class, meta -> {
                meta.setTransformationInterpolationStartDelta(0);
                meta.setLeftRotation(new float[]{0, (float) Math.sin(half), 0, (float) Math.cos(half)});
            });
        }
    }

    static Component symbol(int count) {
        return Component.text("\u273f " + count, Effects.PINK);
    }
}
