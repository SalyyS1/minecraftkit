package io.github.salyys1.seasons.petalrush;

import net.kyori.adventure.audience.Audience;
import net.kyori.adventure.key.Key;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.ShadowColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.title.Title;
import net.kyori.adventure.title.TitlePart;
import net.minestom.server.coordinate.Point;
import net.minestom.server.coordinate.Pos;
import net.minestom.server.coordinate.Vec;
import net.minestom.server.entity.Entity;
import net.minestom.server.entity.EntityType;
import net.minestom.server.entity.metadata.display.TextDisplayMeta;
import net.minestom.server.instance.Instance;
import net.minestom.server.network.packet.server.play.ParticlePacket;
import net.minestom.server.particle.Particle;
import net.minestom.server.timer.TaskSchedule;

import java.time.Duration;

/**
 * The shader effects of the Server Effects pack. They are ordinary titles and text displays; the pack turns marked glyphs and colours into
 * animation. The numbers are the ones of its demo data pack: nothing about them depends on the server software.
 */
final class Effects {
    static final TextColor PINK = TextColor.color(0xF29BB2), GOLD = TextColor.color(0xF2B134), PAPER = TextColor.color(0xFFF8EC), LEAF = TextColor.color(0x7FB069);
    /** Ticks until the wipe covers the whole screen: the moment to teleport. */
    static final int COVERED = 28;
    private static final Key FONT = Key.key("mck", "hud");
    private static final float[] LYING = {-0.7071068f, 0f, 0f, 0.7071068f};

    private Effects() {
    }

    /** The pack translates mck.skin to the first argument. Without the pack the second one is shown. */
    private static Component skinned(String glyphs, TextColor color, Component plain) {
        return Component.translatable("mck.skin").fallback("%2$s")
                .arguments(Component.text(glyphs).font(FONT).color(color).shadowColor(ShadowColor.none()), plain);
    }

    /** Blossoms close over the screen and open again. */
    static void wipe(Audience audience) {
        title(audience, skinned("\ue926\ue904\ue902\ue901", PINK, Component.empty()), Component.empty(), 25, 10, 25);
    }

    /** A gleam runs over text in exactly this colour. */
    static Component shine(Component text) {
        return text.color(TextColor.color(0xF4B03D)).shadowColor(ShadowColor.shadowColor(-15462371));
    }

    static void title(Audience audience, Component title, Component subtitle, int in, int stay, int out) {
        audience.sendTitlePart(TitlePart.TIMES, Title.Times.times(ticks(in), ticks(stay), ticks(out)));
        audience.sendTitlePart(TitlePart.SUBTITLE, subtitle);
        audience.sendTitlePart(TitlePart.TITLE, title);
    }

    private static Duration ticks(int ticks) {
        return Duration.ofMillis(ticks * 50L);
    }

    /** A ring that runs outwards over the ground. The client animates the opacity and the shader reads it as progress. */
    static void ring(Instance instance, Point at, TextColor color, float size) {
        Entity ring = new Entity(EntityType.TEXT_DISPLAY);
        ring.setNoGravity(true);
        ring.editEntityMeta(TextDisplayMeta.class, meta -> {
            meta.setText(skinned(" \n\ue901\ue943\n \n ", color, Component.empty()));
            meta.setBackgroundColor(0);
            meta.setTextOpacity((byte) -128);
            meta.setBrightness(15, 15);
            meta.setLineWidth(4000);
            meta.setLeftRotation(LYING);
            meta.setTranslation(new Vec(0, 0, size / 2));
            meta.setScale(new Vec(size, size, size));
        });
        ring.setInstance(instance, new Pos(at.x(), at.y() + 0.04, at.z(), 180, 0));
        ring.scheduler().scheduleTask(() -> ring.editEntityMeta(TextDisplayMeta.class, meta -> {
            meta.setTransformationInterpolationStartDelta(0);
            meta.setTransformationInterpolationDuration(14);
            meta.setTextOpacity((byte) -1);
        }), TaskSchedule.tick(3), TaskSchedule.stop());
        ring.scheduler().scheduleTask(ring::remove, TaskSchedule.tick(20), TaskSchedule.stop());
    }

    static void particles(Instance instance, Particle particle, Point at, double spread, float speed, int count) {
        instance.sendGroupedPacket(new ParticlePacket(particle, at, new Vec(spread, spread, spread), speed, count));
    }

    static Component gray(Component text) {
        return text.color(NamedTextColor.GRAY);
    }
}
