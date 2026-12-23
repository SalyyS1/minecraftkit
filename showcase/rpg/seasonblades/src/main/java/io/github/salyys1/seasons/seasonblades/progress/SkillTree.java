package io.github.salyys1.seasons.seasonblades.progress;

import io.github.salyys1.seasons.common.config.ConfigReader;
import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.Map;

/** The passive skill tree. A player earns one point per level after the first. */
public final class SkillTree {
    public enum Bonus {
        /** Share of extra damage and healing, 0.04 = +4%. */
        POWER,
        /** Share of cooldown removed. */
        COOLDOWN,
        MAX_MANA,
        MANA_REGEN,
        CRITICAL_CHANCE
    }

    /** @param requires id of the node before this one, or an empty string for a root */
    public record Node(String id, Bonus bonus, double perRank, int maxRank, String requires, int requiredRank) {
    }

    public enum Purchase { OK, NO_POINTS, MAXED, LOCKED }

    private final Map<String, Node> nodes;

    public SkillTree(Map<String, Node> nodes) {
        this.nodes = nodes;
    }

    public static SkillTree read(ConfigReader root) {
        Map<String, Node> nodes = new LinkedHashMap<>();
        for (ConfigReader node : root.getSections("nodes")) {
            String requires = node.readText("requires", "");
            Node parent = nodes.get(requires);
            if (!requires.isEmpty() && parent == null) {
                node.reject("requires", "must name a node that is written above this one, found '" + requires + "'");
            }
            int requiredRank = parent == null ? 0 : node.readInt("required-rank", 1, parent.maxRank());
            nodes.put(node.getId(), new Node(node.getId(), node.readEnum("bonus", Bonus.class),
                    node.readDouble("per-rank", 0, 1000), node.readInt("max-rank", 1, 100), requires, requiredRank));
        }
        return new SkillTree(nodes);
    }

    public Iterable<Node> nodes() {
        return nodes.values();
    }

    /** Points that are not spent yet. Ranks of nodes that were deleted from the config are refunded. */
    public int freePoints(int level, Map<String, Integer> ranks) {
        int spent = nodes.keySet().stream().mapToInt(id -> ranks.getOrDefault(id, 0)).sum();
        return level - 1 - spent;
    }

    public Purchase check(String id, int level, Map<String, Integer> ranks) {
        Node node = nodes.get(id);
        if (node == null || ranks.getOrDefault(node.requires(), 0) < node.requiredRank()) {
            return Purchase.LOCKED;
        }
        if (ranks.getOrDefault(id, 0) >= node.maxRank()) {
            return Purchase.MAXED;
        }
        return freePoints(level, ranks) > 0 ? Purchase.OK : Purchase.NO_POINTS;
    }

    public Map<Bonus, Double> bonuses(Map<String, Integer> ranks) {
        Map<Bonus, Double> total = new EnumMap<>(Bonus.class);
        for (Node node : nodes.values()) {
            int rank = Math.min(ranks.getOrDefault(node.id(), 0), node.maxRank());
            total.merge(node.bonus(), rank * node.perRank(), Double::sum);
        }
        return total;
    }
}
