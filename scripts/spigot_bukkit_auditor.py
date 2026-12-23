"""Offline `bukkit.yml` & `spigot.yml` Anti-Lag & Entity-Budget Auditor (SPG-001..005).

From Minecraft 26.4 on Paper reads neither file: their settings live in config/paper-global.yml and config/paper-world-defaults.yml,
some under other names. MOVED says where each one went; read from the files that Paper 26.3 and 26.4.1 write (December 2026).
"""

from __future__ import annotations

import re
from typing import Any


GLOBAL, WORLD = "config/paper-global.yml", "config/paper-world-defaults.yml"
_W = "world-settings/default/"
MOVED: dict[tuple[str, str], tuple[str, str]] = {
    **{("bukkit.yml", old): (GLOBAL, new) for old, new in {
        "settings/allow-end": "misc/enable-end", "settings/connection-throttle": "misc/connection-throttle", "settings/permissions-file": "misc/permissions-file", "settings/query-plugins": "misc/query-plugins",
        "settings/update-folder": "misc/update-folder", "settings/minimum-api": "misc/minimum-api", "settings/use-map-color-cache": "misc/use-map-color-cache", "settings/deprecated-verbose": "misc/deprecated-verbose",
        "settings/shutdown-message": "messages/kick/shutdown", "ticks-per/autosave": "misc/auto-save-interval"}.items()},
    **{("bukkit.yml", f"{group}/{old}"): (WORLD, f"entities/spawning/{place}/{new}") for group, place, names in (
        ("spawn-limits", "spawn-limits", {"monsters": "monster", "animals": "creature", "water-animals": "water_creature", "water-ambient": "water_ambient", "water-underground-creature": "underground_water_creature", "axolotls": "axolotls", "ambient": "ambient"}),
        ("ticks-per", "ticks-per-spawn", {"monster-spawns": "monster", "animal-spawns": "creature", "water-spawns": "water_creature", "water-ambient-spawns": "water_ambient", "water-underground-creature-spawns": "underground_water_creature", "axolotl-spawns": "axolotls", "ambient-spawns": "ambient"}),
    ) for old, new in names.items()},
    **{("spigot.yml", old): (GLOBAL, new) for old, new in {
        "settings/bungeecord": "proxies/bungee-cord/enabled", "settings/timeout-time": "watchdog/timeout-seconds", "settings/restart-on-crash": "watchdog/restart-on-crash", "settings/restart-script": "watchdog/restart-script",
        "settings/moved-wrongly-threshold": "anticheat/moved-wrongly-threshold", "settings/moved-too-quickly-multiplier": "anticheat/moved-too-quickly-multiplier", "settings/netty-threads": "misc/netty-threads", "settings/debug": "logging/debug",
        "settings/sample-count": "players/sample-count", "settings/player-shuffle": "players/connection-shuffle-interval", "settings/user-cache-size": "players/user-cache-size", "settings/save-user-cache-on-stop-only": "players/save-user-cache-on-stop-only",
        "settings/log-villager-deaths": "logging/villager-deaths", "settings/log-named-deaths": "logging/named-living-entity-deaths", "commands/log": "logging/command-execution", "commands/tab-complete": "commands/tab-completion",
        "commands/send-namespaced": "commands/send-namespaced-commands", "commands/silent-commandblock-console": "commands/silent-command-block-console", "messages/whitelist": "messages/kick/whitelist", "messages/server-full": "messages/kick/server-full",
        "messages/outdated-client": "messages/kick/outdated-client", "messages/outdated-server": "messages/kick/outdated-server", "messages/restart": "messages/kick/restart", "advancements/disable-saving": "advancements/disable-saving",
        "players/disable-saving": "players/disable-saving", "stats/disable-saving": "stats/disable-saving", "settings/attribute/maxHealth/max": "attributes/overrides/minecraft:max_health/max", "settings/attribute/maxAbsorption/max": "attributes/overrides/minecraft:max_absorption/max",
        "settings/attribute/movementSpeed/max": "attributes/overrides/minecraft:movement_speed/max", "settings/attribute/attackDamage/max": "attributes/overrides/minecraft:attack_damage/max"}.items()},
    **{("spigot.yml", _W + old): (WORLD, new) for old, new in {
        "view-distance": "chunks/view-distance", "simulation-distance": "chunks/simulation-distance", "unload-frozen-chunks": "chunks/unload-frozen-chunks", "merge-radius/item": "entities/behavior/merge-radius/item", "merge-radius/exp": "entities/behavior/merge-radius/experience",
        "mob-spawn-range": "entities/spawning/mob-spawn-range", "item-despawn-rate": "entities/spawning/item-despawn-rate", "arrow-despawn-rate": "entities/spawning/arrow-despawn-rate", "trident-despawn-rate": "entities/spawning/trident-despawn-rate",
        "zombie-aggressive-towards-villager": "entities/behavior/zombie-aggressive-towards-villager", "nerf-spawner-mobs": "entities/spawning/spawner-mobs/nerf", "enable-zombie-pigmen-portal-spawns": "entities/spawning/portal-zombified-piglins/enabled",
        "hanging-tick-frequency": "tick-rates/hanging-entity-check", "ticks-per/hopper-transfer": "tick-rates/hopper-transfer", "ticks-per/hopper-check": "tick-rates/hopper-check", "hopper-amount": "hopper/amount", "hopper-can-load-chunks": "hopper/can-load-chunks",
        "max-tnt-per-tick": "fixes/max-tnt-per-tick", "thunder-chance": "environment/thunder-chance", "wither-spawn-sound-radius": "misc/sound-radius/wither-spawn", "end-portal-sound-radius": "misc/sound-radius/end-portal", "dragon-death-sound-radius": "misc/sound-radius/dragon-death",
        **{f"entity-tracking-range/{o}": f"entities/tracking-range/{n}" for o, n in (("players", "player"), ("animals", "animal"), ("monsters", "monster"), ("misc", "misc"), ("display", "display"), ("other", "other"))}}.items()},
}
# whole groups that kept their names
GROUPS = ((_W + "entity-activation-range/", "entities/activation-range/"), (_W + "hunger/", "hunger/"))
GROWTH = {"torchflower": "torch-flower", "netherwart": "nether-wart", "sweetberry": "sweet-berry", "twistingvines": "twisting-vines", "weepingvines": "weeping-vines", "cavevines": "cave-vines", "glowberry": "glow-berry", "pitcherplant": "pitcher-plant"}


def moved(file: str, name: str, minecraft: str) -> tuple[str, str]:
    """(file, setting) of this version for a setting as 26.3 and older name it; / separates the levels."""
    if tuple(int(n) for n in re.findall(r"\d+", minecraft)) < (26, 4):
        return file, name
    if (file, name) in MOVED:
        return MOVED[file, name]
    if file == "spigot.yml":
        for old, new in GROUPS:
            if name.startswith(old):
                return WORLD, new + name.removeprefix(old)
        grows = re.fullmatch(_W + r"growth/(\w+)-modifier", name)
        if grows:
            return WORLD, "growth-modifiers/" + GROWTH.get(grows[1], grows[1])
    return file, name


NEW_WORDS = (("bukkit.yml monster spawn limit", "monster spawn limit"), ("spawn-limits.monsters", "entities.spawning.spawn-limits.monster"), ("spigot.yml entity-activation-range", "entities.activation-range"), ("entity-activation-range.monsters", "entities.activation-range.monsters"),
             ("`merge-radius.exp: 4.5`", "`merge-radius.experience: 4.5`"), ("merge-radius.", "entities.behavior.merge-radius."), ("`mob-spawn-range: 5`", "`entities.spawning.mob-spawn-range: 5`"), ("spigot.yml uses", "paper-global.yml uses"),
             ("set `bungeecord: false`", "set `proxies.bungee-cord.enabled: false`"), ("`bungeecord: true` forwarding", "BungeeCord forwarding"))


def is_new_form(config_text: str) -> bool:
    """Settings as Paper 26.4 and later write them."""
    version = re.search(r"(?m)^_version:\s*(\d+)", config_text)
    return int(version[1]) >= 32 if version else bool(re.search(r"(?m)^ +activation-range:|^ +portal-zombified-piglins:|^ +bungee-cord:\s*\n(?:\s*#.*\n)*\s*enabled:", config_text))


def audit_bukkit_spigot_yml(config_text: str) -> dict[str, Any]:
    """Audit bukkit.yml / spigot.yml snippets offline for entity & tick-lag traps."""
    if not isinstance(config_text, str) or not config_text.strip():
        raise ValueError("'config_text' must be a non-empty bukkit.yml or spigot.yml string.")

    findings: list[dict[str, str]] = []
    lower = config_text.lower()
    new = is_new_form(config_text)

    m_mob = re.search(r"\bspawn-limits:[\s\S]{0,260}?\bmonster\s*:\s*(\d+)", lower) if new else re.search(r"\bmonsters\s*:\s*(\d+)", lower)
    if m_mob and int(m_mob.group(1)) > 60:
        findings.append({
            "rule_id": "SPG-001",
            "severity": "warning",
            "title": "High bukkit.yml monster spawn limit increases AI tick load",
            "detail": f"spawn-limits.monsters is {m_mob.group(1)} (> 60).",
            "remediation": "Lower `spawn-limits.monsters` to 35-50 (paired with `per-player-mob-spawns: true` in Paper).",
        })

    m_act = re.search(r"activation-range:[\s\S]{0,1600}?\bmonsters\s*:\s*(\d+)" if new else r"entity-activation-range:[\s\S]{0,160}?\bmonsters\s*:\s*(\d+)", lower)
    if m_act and int(m_act.group(1)) > 28:
        findings.append({
            "rule_id": "SPG-002",
            "severity": "warning",
            "title": "Wide spigot.yml entity-activation-range wastes CPU on distant mobs",
            "detail": f"entity-activation-range.monsters is {m_act.group(1)} blocks (> 28).",
            "remediation": "Set `monsters: 24`, `animals: 16`, `raiders: 48`, `misc: 8` for high-player-count survival.",
        })

    m_item = re.search(r"merge-radius:[\s\S]{0,600}?\bitem\s*:\s*(\d+(?:\.\d+)?)" if new else r"merge-radius:[\s\S]{0,80}?\bitem\s*:\s*(\d+(?:\.\d+)?)", lower)
    if m_item and float(m_item.group(1)) < 2.5:
        findings.append({
            "rule_id": "SPG-003",
            "severity": "warning",
            "title": "Small `merge-radius.item` leaves excessive ground item entities",
            "detail": f"merge-radius.item is {m_item.group(1)} (< 2.5).",
            "remediation": "Raise `merge-radius.item: 3.5` and `merge-radius.exp: 4.5` to collapse farm drops.",
        })

    m_range = re.search(r"\bmob-spawn-range\s*:\s*(\d+)", lower)
    if m_range and int(m_range.group(1)) > 6:
        findings.append({
            "rule_id": "SPG-004",
            "severity": "warning",
            "title": "Large `mob-spawn-range` spawns mobs in unticked outer chunks",
            "detail": f"mob-spawn-range is {m_range.group(1)} (> 6).",
            "remediation": "Set `mob-spawn-range: 5` or `6` (must stay <= simulation-distance - 1).",
        })

    if re.search(r"\bbungeecord\s*:\s*true\b", lower) or new and re.search(r"\bbungee-cord:\s*\n(?:\s*#.*\n)*\s*enabled:\s*true\b", lower):
        findings.append({
            "rule_id": "SPG-005",
            "severity": "error",
            "title": "Legacy `bungeecord: true` forwarding enabled (vulnerable to UUID spoofing if port exposed)",
            "detail": "spigot.yml uses legacy unauthenticated BungeeCord forwarding.",
            "remediation": "Migrate to Velocity modern HMAC forwarding (`mc_ops_plan_proxy_migration`) and set `bungeecord: false`.",
        })

    if new:                                                             # the same advice with the names of today
        for finding in findings:
            for old, now in NEW_WORDS:
                finding.update({k: v.replace(old, now) for k, v in finding.items() if k not in ("rule_id", "severity")})

    errors = sum(1 for f in findings if f["severity"] == "error")
    warns = sum(1 for f in findings if f["severity"] == "warning")
    grade = "F" if errors >= 2 else ("D" if errors == 1 else ("C" if warns >= 3 else ("B" if warns >= 1 else "A")))
    color = "brightgreen" if grade == "A" else ("green" if grade == "B" else ("yellow" if grade == "C" else "red"))
    return {
        "ok": errors == 0,
        "status": "fail" if errors > 0 else ("warn" if warns > 0 else "pass"),
        "grade": grade,
        "error_count": errors,
        "warning_count": warns,
        "findings": findings,
        "badge_json": {
            "schemaVersion": 1,
            "label": "spigot/bukkit",
            "message": f"grade {grade} · {errors} errors · {warns} warnings",
            "color": color,
        },
    }
