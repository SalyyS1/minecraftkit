package io.github.salyys1.bossstage.data;

import java.util.List;
import java.util.function.Consumer;
import java.util.function.Predicate;

/** Replaces particle and sound ids that this server does not know, and names every one of them. */
public final class IdCheck {
    public static final String SPARE_PARTICLE = "minecraft:crit";
    public static final String SPARE_SOUND = "minecraft:entity.generic.explode";

    private final Predicate<String> particleWorks;
    private final Predicate<String> soundExists;

    public IdCheck(Predicate<String> particleWorks, Predicate<String> soundExists) {
        this.particleWorks = particleWorks;
        this.soundExists = soundExists;
    }

    public BossSpec clean(BossSpec boss, Consumer<String> report) {
        List<SkillSpec> skills = boss.skills().stream().map(skill -> new SkillSpec(skill.id(), skill.was(), skill.name(), skill.clip(),
                skill.length(), skill.cooldown(), skill.minRange(), skill.maxRange(), skill.phase(),
                clean(skill.charge(), wrong -> report.accept(boss.id() + ", " + skill.id() + ": " + wrong)),
                skill.hits().stream().map(hit -> clean(hit, wrong -> report.accept(boss.id() + ", " + skill.id() + ": " + wrong))).toList())).toList();
        return new BossSpec(boss.id(), boss.name(), boss.title(), boss.scale(), boss.width(), boss.height(), boss.health(),
                boss.speed(), boss.walkSpeed(), boss.barColor(), boss.second(), skills);
    }

    private Charge clean(Charge charge, Consumer<String> report) {
        return charge == null ? null : new Charge(charge.from(), pick(charge.particle(), particleWorks, SPARE_PARTICLE, "particle", report));
    }

    private HitSpec clean(HitSpec hit, Consumer<String> report) {
        return new HitSpec(hit.at(), hit.shape(), hit.radius(), hit.width(), hit.length(), hit.angle(), hit.damage(), hit.push(),
                hit.lift(), hit.effect(), pick(hit.particle(), particleWorks, SPARE_PARTICLE, "particle", report),
                pick(hit.sound(), soundExists, SPARE_SOUND, "sound", report));
    }

    /** An empty id is a choice, not a mistake. */
    private static String pick(String id, Predicate<String> works, String spare, String kind, Consumer<String> report) {
        if (id.isEmpty() || works.test(id)) {
            return id;
        }
        report.accept("unknown " + kind + " " + id + ", using " + spare);
        return spare;
    }
}
