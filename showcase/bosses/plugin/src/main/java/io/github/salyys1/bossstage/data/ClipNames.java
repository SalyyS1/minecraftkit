package io.github.salyys1.bossstage.data;

import java.util.function.Predicate;

/** Finds the clip of a model for what the plugin wants to show. */
public final class ClipNames {
    private static final String OLD_SECOND_FORM = "2";

    private ClipNames() {
    }

    /**
     * The same clip in the second phase: "walk_rage" for the word "rage", or "walk2". Most clips serve both phases, then the
     * clip itself is played and only the parts that are shown differ.
     */
    public static String secondPhase(String clip, String word, Predicate<String> exists) {
        String named = clip + "_" + word;
        String numbered = clip + OLD_SECOND_FORM;
        return exists.test(named) ? named : exists.test(numbered) ? numbered : clip;
    }

    /** The clip that config.yml names for a job such as "greet". A model without it may have a clip named like the job. */
    public static String job(String job, String configured, Predicate<String> exists) {
        return configured != null && exists.test(configured) ? configured : job;
    }
}
