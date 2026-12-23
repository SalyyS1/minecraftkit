package io.github.salyys1.bossstage.data;

import java.util.List;

/**
 * How a boss looks in its second phase.
 *
 * @param at share of health at which it starts; 0 means there is none
 * @param clip the clip of the change
 * @param word end of loops that exist twice: "rage" for walk_rage
 * @param show bones that stay hidden until then; everything below them comes along
 * @param hide bones that are gone once the change is over
 */
public record SecondForm(double at, String clip, String word, List<String> show, List<String> hide) {
    public SecondForm {
        show = List.copyOf(show);
        hide = List.copyOf(hide);
    }
}
