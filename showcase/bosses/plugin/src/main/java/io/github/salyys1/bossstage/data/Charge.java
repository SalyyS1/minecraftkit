package io.github.salyys1.bossstage.data;

/**
 * Light or smoke that gathers on a part of the boss before the first hit of a skill.
 *
 * @param from name of a bone, such as "lightning_ball" in the mouth of the dragon
 * @param particle id of a particle that needs no extra data
 */
public record Charge(String from, String particle) {
}
