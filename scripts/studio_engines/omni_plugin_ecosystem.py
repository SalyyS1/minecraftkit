#!/usr/bin/env python3
"""Reusable multi-plugin Minecraft RPG ecosystem config compiler and ModelEngine R4.2.0 blueprint validator.

Compiles clean-room, production-ready YAML/JSON configurations for:
  1. Kill Effects Runtime (MythicMobs + ModelEngine + Nexo 1.28 + ItemsAdder + DeluxeMenus)
  2. 3D Multi-Actor Scenes, Modular Cosmetics & Class-Selection Podium (MythicMobs + MEG R4.2.0 + DeluxeMenus)
  3. MotionMaker 1.1.0 Kinetic Structures (Slide/Hinge/Spin/Orbit/Oscillate/Path engines)
  4. CosmeticsCore 1.3.13 Wardrobe Room & Wearable/Companion Cosmetics
  5. MythicCrucible 5.13.1 Skill-Weapons & Multi-State Furniture
  6. Nexo 1.28 Native Pack Configs (Items, Furniture, Connectables, Crops, Glyphs, Sounds)
  7. HexoUI Ecosystem (HexoDialogues 1.0.0, GameUI 0.0.34, HexoWiki 1.0.5, MythicHUD 1.3.6 / OmniHUD)
  8. ModelEngine R4.2.0 Advanced Blueprint Validator (12 BoneBehaviorTypes + role invariants)
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import yaml

# ---------------------------------------------------------------------------
# Canonical Constants & 50-Asset Studio Catalog
# ---------------------------------------------------------------------------

DEFAULT_NAMESPACE = "mypack"

CANONICAL_CHANGEPART_SLOTS: Tuple[str, ...] = (
    "h_hat",
    "backpack",
    "right_item",
    "left_item",
    "left_pant",
    "right_pant",
)

MEG42_BONE_BEHAVIOR_TYPES: Tuple[str, ...] = (
    "HEAD",
    "GHOST",
    "MOUNT",
    "SUB_HITBOX",
    "NAMETAG",
    "ITEM",
    "SEGMENT",
    "TAIL",
    "LEASH",
    "PLAYER_LIMB",
    "USER_LIMB",
    "IK",
)

MOTIONMAKER_ENGINES: Tuple[str, ...] = (
    "SlideEngine",
    "HingeEngine",
    "SpinEngine",
    "OrbitEngine",
    "OscillateEngine",
    "PathEngine",
)

COSMETICSCORE_TYPES: Tuple[str, ...] = (
    "HAT",
    "BODY_ITEM",
    "BODY_ENTITY_ITEMSADDER",
    "BALLOON",
    "BALLOON_ENTITY_ITEMSADDER",
    "BALLOON_ENTITY_MEG",
)

COSMETICSCORE_SLOT_RGB_STATES: Dict[str, str] = {
    "owned": "74,222,128",
    "not_owned": "148,163,184",
    "wearing": "250,204,21",
    "wearing_preview": "56,189,248",
    "max_amount_reached_owned": "251,146,60",
    "max_amount_reached_not_owned": "248,113,113",
}

HEXO_DIALOGUE_ACTION_TYPES: Tuple[str, ...] = (
    "PAGE",
    "DIALOGUE",
    "COMMAND",
    "MESSAGE",
    "SOUND",
    "SET_FLAG",
    "REMOVE_FLAG",
    "SET_COUNTER",
    "ADD_COUNTER",
    "TAKE_ITEM",
)

HEXO_DIALOGUE_CONDITION_TYPES: Tuple[str, ...] = (
    "PERMISSION",
    "NO_PERMISSION",
    "PLACEHOLDER",
    "FLAG",
    "NO_FLAG",
    "COUNTER",
    "ITEM",
)

HEXO_WIKI_SECTION_KINDS: Tuple[str, ...] = (
    "TEXT",
    "STATS",
    "CRAFTING",
    "SKILLS",
    "DROPS",
)

CLASS_SELECT_CAMERA_CONSTANTS: Dict[str, Any] = {
    "model-center-forward": 4.0,
    "model-center-right": 0.0,
    "model-center-up": 0.0,
    "orbit-radius": 5.0,
    "orbit-pitch": -20.0,
    "orbit-height": 1.0,
    "look-at-height": 1.15,
    "orbit-speed-deg-per-tick": 1.2,
    "full-orbit-approx-sec": 15.0,
    "smooth-factor": 0.12,
    "orbit-ramp-ticks": 25,
    "orbit-bob-amplitude": 0.0,
    "orbit-keyframe-ticks": 3,
    "orbit-interpolation-ticks": 3,
    "model-spawn-retries": 4,
    "model-warmup-ticks": 4,
}


@dataclass(frozen=True)
class KillEffectSpec:
    effect_id: str
    display_name: str
    archetype: str
    sound_slug: str
    particle: str
    vfx_bone: str
    hide_ticks: int
    remove_ticks: int
    custom_model_data: int
    color_hex: str
    summary: str


DEFAULT_KILL_EFFECTS: Tuple[KillEffectSpec, ...] = (
    KillEffectSpec(
        effect_id="celestial_constellation_ascend_kfx",
        display_name="Celestial Constellation Ascend",
        archetype="soul_ascension",
        sound_slug="kfx_celestial_constellation_ascend",
        particle="end_rod",
        vfx_bone="constellation_halo",
        hide_ticks=56,
        remove_ticks=58,
        custom_model_data=71001,
        color_hex="#60B0FF",
        summary="Victim rig collapses while a translucent starlight constellation spirit ascends.",
    ),
    KillEffectSpec(
        effect_id="frost_glacier_shatter_kfx",
        display_name="Frost Glacier Shatter",
        archetype="shard_shatter",
        sound_slug="kfx_frost_glacier_shatter",
        particle="snowflake",
        vfx_bone="glacier_shards",
        hide_ticks=52,
        remove_ticks=54,
        custom_model_data=71002,
        color_hex="#BAE6FD",
        summary="Six-limb crystalline ice encasement fractures into outward-scattering frost shards.",
    ),
    KillEffectSpec(
        effect_id="sakura_petal_vortex_kfx",
        display_name="Sakura Petal Vortex",
        archetype="aurora_ribbon",
        sound_slug="kfx_sakura_petal_vortex",
        particle="cherry_leaves",
        vfx_bone="petal_curtain",
        hide_ticks=58,
        remove_ticks=60,
        custom_model_data=71003,
        color_hex="#F9A8D4",
        summary="Curved blossom ribbon curtains spiral upward around the levitating victim.",
    ),
    KillEffectSpec(
        effect_id="abyssal_reaper_chains_kfx",
        display_name="Abyssal Reaper Chains",
        archetype="plasma_nova",
        sound_slug="kfx_abyssal_reaper_chains",
        particle="soul_fire_flame",
        vfx_bone="reaper_chains",
        hide_ticks=54,
        remove_ticks=56,
        custom_model_data=71004,
        color_hex="#B060FF",
        summary="Imploding void core erupts with jagged emissive chains pulling the victim under.",
    ),
    KillEffectSpec(
        effect_id="solar_supernova_pillar_kfx",
        display_name="Solar Supernova Pillar",
        archetype="prismatic_beam",
        sound_slug="kfx_solar_supernova_pillar",
        particle="flame",
        vfx_bone="solar_monolith",
        hide_ticks=55,
        remove_ticks=57,
        custom_model_data=71005,
        color_hex="#FF9224",
        summary="Central golden monolith and sharp radial light planes erupt in a solar column.",
    ),
    KillEffectSpec(
        effect_id="jade_dragon_spirit_kfx",
        display_name="Jade Dragon Spirit",
        archetype="orbital_orrery",
        sound_slug="kfx_jade_dragon_spirit",
        particle="happy_villager",
        vfx_bone="jade_orbit_ring",
        hide_ticks=58,
        remove_ticks=60,
        custom_model_data=71006,
        color_hex="#10B981",
        summary="Twin jade spirit rings and voxel dragon coils orbit outward before vanishing.",
    ),
)


@dataclass(frozen=True)
class SceneSpec:
    scene_id: str
    display_name: str
    npc_slug: str
    npc_title: str
    npc_subtitle: str
    is_multi_actor: bool
    interact_anim: str
    idle_stance_anim: str
    appear_anim: str
    seat_bones: Tuple[str, ...]
    hitbox_bones: Tuple[str, ...]
    segment_bones: Tuple[str, ...]
    particle: str
    particle_bone: str
    default_skin: str
    summary: str


DEFAULT_SCENES: Tuple[SceneSpec, ...] = (
    SceneSpec(
        scene_id="emberforge_blacksmith_scene",
        display_name="Emberforge Blacksmith Diorama",
        npc_slug="emberforge_blacksmith",
        npc_title="Master Torin of Emberforge",
        npc_subtitle="Relic Weaponsmith",
        is_multi_actor=False,
        interact_anim="hammer_temper",
        idle_stance_anim="idle_anvil",
        appear_anim="greet_hammer",
        seat_bones=("p_seat_stool",),
        hitbox_bones=("b_anvil_hitbox", "b_bellows_hitbox"),
        segment_bones=("seg_bellows_chain",),
        particle="lava",
        particle_bone="b_anvil_hitbox",
        default_skin="skin_blacksmith_01",
        summary="Animated master smith tempering solaris steel beside a live glowing forge anvil.",
    ),
    SceneSpec(
        scene_id="sakura_lantern_tavern_scene",
        display_name="Sakura Lantern Tavern Diorama",
        npc_slug="sakura_tavern_keeper",
        npc_title="Hostess Hana",
        npc_subtitle="Sakura Lantern Tavern",
        is_multi_actor=True,
        interact_anim="mug_clink_toast",
        idle_stance_anim="idle_pour",
        appear_anim="bow_welcome",
        seat_bones=("p_seat1", "p_seat2"),
        hitbox_bones=("b_mug_hitbox", "b_counter_hitbox"),
        segment_bones=("seg_lantern_cord",),
        particle="cherry_leaves",
        particle_bone="b_mug_hitbox",
        default_skin="skin_tavern_01",
        summary="Synchronized two-actor tavern diorama with shared mug-clink timing and lantern sway.",
    ),
    SceneSpec(
        scene_id="celestial_class_select_podium_scene",
        display_name="Celestial Class-Select Podium",
        npc_slug="celestial_class_council",
        npc_title="Archon Valen",
        npc_subtitle="Council of Class Leaders",
        is_multi_actor=True,
        interact_anim="council_salute",
        idle_stance_anim="idle_council",
        appear_anim="descend_podium",
        seat_bones=("p_seat_podium",),
        hitbox_bones=("b_portal_arch", "b_astrolabe_core"),
        segment_bones=("seg_astrolabe_ring", "seg_portal_chain"),
        particle="end_rod",
        particle_bone="b_astrolabe_core",
        default_skin="skin_council_01",
        summary="Octagonal marble dais with orbital camera rig, five hero entrances, and 130-tick portal outro.",
    ),
    SceneSpec(
        scene_id="arcane_alchemist_sanctum_scene",
        display_name="Arcane Alchemist Sanctum",
        npc_slug="arcane_sanctum_alchemist",
        npc_title="Alchemist Sylva",
        npc_subtitle="Sanctum Brewmaster",
        is_multi_actor=False,
        interact_anim="brew_transmute",
        idle_stance_anim="idle_stir",
        appear_anim="tome_flourish",
        seat_bones=("p_seat_study",),
        hitbox_bones=("b_cauldron_hitbox", "b_alembic_hitbox"),
        segment_bones=("seg_chain_root", "seg_chain_hook"),
        particle="witch",
        particle_bone="b_cauldron_hitbox",
        default_skin="skin_alchemist_01",
        summary="Animated brewmaster stirring an arcane cauldron beneath suspended crystalline alembics.",
    ),
)


@dataclass(frozen=True)
class WeaponSpec:
    item_id: str
    display_name: str
    material: str
    custom_model_data: int
    attack_damage: float
    attack_speed: float
    color_hex: str
    swing_skill: str
    use_skill: str
    equip_skill: str
    break_skill: Optional[str]
    sound_id: str
    summary: str


DEFAULT_GLOSSY_WEAPONS: Tuple[WeaponSpec, ...] = (
    WeaponSpec(
        item_id="solaris_greatsword_3d",
        display_name="Solaris Greatsword",
        material="NETHERITE_SWORD",
        custom_model_data=72001,
        attack_damage=12.5,
        attack_speed=-2.5,
        color_hex="#FF9224",
        swing_skill="OmniWeapon-SolarisWave",
        use_skill="OmniWeapon-SolarisFlare",
        equip_skill="OmniWeapon-SolarisAura",
        break_skill=None,
        sound_id="omnistudio:weapons.solaris_cleave",
        summary="Sun-forged glossy greatsword projecting a searing arc on heavy swing.",
    ),
    WeaponSpec(
        item_id="solaris_battleaxe_3d",
        display_name="Solaris Battleaxe",
        material="NETHERITE_AXE",
        custom_model_data=72002,
        attack_damage=14.0,
        attack_speed=-2.9,
        color_hex="#E0361C",
        swing_skill="OmniWeapon-EmberCleave",
        use_skill="OmniWeapon-GroundShatter",
        equip_skill="OmniWeapon-SolarisAura",
        break_skill="OmniWeapon-TimberSear",
        sound_id="omnistudio:weapons.solaris_cleave",
        summary="Heavy twin-bevel solar battleaxe capable of seismic ground slams.",
    ),
    WeaponSpec(
        item_id="solaris_astral_scythe_3d",
        display_name="Solaris Astral Scythe",
        material="NETHERITE_HOE",
        custom_model_data=72003,
        attack_damage=11.0,
        attack_speed=-2.2,
        color_hex="#B060FF",
        swing_skill="OmniWeapon-AstralReap",
        use_skill="OmniWeapon-VoidPull",
        equip_skill="OmniWeapon-AstralShroud",
        break_skill=None,
        sound_id="omnistudio:weapons.astral_reap",
        summary="Curved astral crescent blade that pulls distant targets inward.",
    ),
    WeaponSpec(
        item_id="solaris_runed_pickaxe_3d",
        display_name="Solaris Runed Pickaxe",
        material="NETHERITE_PICKAXE",
        custom_model_data=72004,
        attack_damage=7.5,
        attack_speed=-2.6,
        color_hex="#EAB308",
        swing_skill="OmniWeapon-SparkStrike",
        use_skill="OmniWeapon-VeinPulse",
        equip_skill="OmniWeapon-HasteSigil",
        break_skill="OmniWeapon-RunedVeinMine",
        sound_id="omnistudio:weapons.runed_strike",
        summary="Runed excavation pickaxe pulsing with ore-resonating fissures on block break.",
    ),
    WeaponSpec(
        item_id="solaris_sunblade_katana_relic",
        display_name="Solaris Sunblade Katana",
        material="NETHERITE_SWORD",
        custom_model_data=72005,
        attack_damage=10.5,
        attack_speed=-1.8,
        color_hex="#FFF394",
        swing_skill="OmniWeapon-IaidoFlash",
        use_skill="OmniWeapon-SunstepDash",
        equip_skill="OmniWeapon-BladeFocus",
        break_skill=None,
        sound_id="omnistudio:weapons.katana_draw",
        summary="High-gloss folded sunblade tuned for rapid iaido dash slashes.",
    ),
    WeaponSpec(
        item_id="celestial_starlight_greatsword",
        display_name="Celestial Starlight Greatsword",
        material="DIAMOND_SWORD",
        custom_model_data=72006,
        attack_damage=11.5,
        attack_speed=-2.3,
        color_hex="#60B0FF",
        swing_skill="OmniWeapon-StarlightArc",
        use_skill="OmniWeapon-MeteorCall",
        equip_skill="OmniWeapon-StarlightMantle",
        break_skill=None,
        sound_id="omnistudio:weapons.starlight_chime",
        summary="Crystalline starlight blade with specular facet highlights and meteor cleave.",
    ),
    WeaponSpec(
        item_id="frostbite_crystal_katana",
        display_name="Frostbite Crystal Katana",
        material="DIAMOND_SWORD",
        custom_model_data=72007,
        attack_damage=10.0,
        attack_speed=-1.9,
        color_hex="#BAE6FD",
        swing_skill="OmniWeapon-GlacierEdge",
        use_skill="OmniWeapon-FrostBlink",
        equip_skill="OmniWeapon-RimeShield",
        break_skill=None,
        sound_id="omnistudio:weapons.frost_slice",
        summary="Glacial crystal katana applying chilling rime trails on rapid strikes.",
    ),
    WeaponSpec(
        item_id="sakura_bloom_staff",
        display_name="Sakura Bloom Staff",
        material="TRIDENT",
        custom_model_data=72008,
        attack_damage=9.0,
        attack_speed=-2.1,
        color_hex="#F9A8D4",
        swing_skill="OmniWeapon-PetalGust",
        use_skill="OmniWeapon-BlossomSanctuary",
        equip_skill="OmniWeapon-SpringWard",
        break_skill=None,
        sound_id="omnistudio:weapons.petal_cast",
        summary="Lacquered sakura channel staff summoning healing blossom fields.",
    ),
)


def get_default_50_catalog() -> List[Dict[str, Any]]:
    """Return the canonical 50-asset OmniStudio catalog across all 7 product families."""
    entries: List[Dict[str, Any]] = []

    bosses = [
        ("abyssal_sovereign_boss", "Abyssal Sovereign Boss", "cleave_combo"),
        ("infernal_elder_dragon", "Infernal Elder Dragon", "fire_breath"),
        ("crystal_colossus_boss", "Crystal Colossus Boss", "seismic_smash"),
        ("soul_reaper_wraith", "Soul Reaper Wraith", "whirlwind_reap"),
        ("celestial_serpent_dragon", "Celestial Serpent Dragon", "celestial_coil_breath"),
        ("crimson_phoenix_boss", "Crimson Phoenix Boss", "solar_nova_dive"),
        ("shogun_samurai_boss", "Shogun Samurai Boss", "iaido_draw"),
        ("abyssal_arachnid_queen", "Abyssal Arachnid Queen", "venom_pounce"),
        ("clockwork_titan_boss", "Clockwork Titan Boss", "piston_overdrive"),
        ("kitsune_miko_guardian_hybrid", "Kitsune Miko Guardian", "spirit_naginata_slash"),
        ("oni_shogun_overlord_hybrid", "Oni Shogun Overlord", "dual_odachi_cross_slash"),
        ("astral_archmage_sanctum_hybrid", "Astral Archmage", "arcane_sigil_cast"),
    ]
    for aid, title, skill in bosses:
        entries.append(
            {
                "asset_id": aid,
                "family": "bosses",
                "title": title,
                "action_label": skill,
                "preview_type": "MOB",
                "summary": f"ModelEngine R4.2.0 raid encounter featuring signature {skill} choreography.",
            }
        )

    for w in DEFAULT_GLOSSY_WEAPONS:
        entries.append(
            {
                "asset_id": w.item_id,
                "family": "weapons",
                "title": w.display_name,
                "action_label": w.use_skill,
                "preview_type": "ITEM",
                "summary": w.summary,
            }
        )

    furniture_crops = [
        ("arcanist_spell_table", "Arcanist Spell Table", "book_levitate", "ITEM"),
        ("mimic_treasure_chest", "Mimic Treasure Chest", "open_treasure", "ITEM"),
        ("royal_dragon_throne", "Royal Dragon Throne", "banner_sway", "ITEM"),
        ("celestial_runestone_portal", "Celestial Runestone Portal", "portal_surge", "ITEM"),
        ("starlight_berry_crop", "Starlight Berry Crop", "growth_cycle", "ITEM"),
        ("lunar_lotus_crop", "Lunar Lotus Crop", "growth_cycle", "ITEM"),
        ("abyssal_lanternfish_fishing", "Abyssal Lanternfish & Rod", "swim_bite", "ITEM"),
    ]
    for aid, title, skill, ptype in furniture_crops:
        entries.append(
            {
                "asset_id": aid,
                "family": "furniture_crops_fishing",
                "title": title,
                "action_label": skill,
                "preview_type": ptype,
                "summary": f"Interactive world prop and resource asset supporting {skill} state transitions.",
            }
        )

    pets_cosmetics = [
        ("nine_tail_kitsune_pet", "Nine-Tail Kitsune Pet", "foxfire_pounce", "MOB"),
        ("runebound_war_stag_mount", "Runebound War-Stag Mount", "gallop_rear", "MOB"),
        ("valkyrie_seraph_wings", "Valkyrie Seraph Wings", "wing_flap", "ITEM"),
        ("wayfarer_adventurer_backpack", "Wayfarer Adventurer Backpack", "lantern_sway", "ITEM"),
        ("aqua_slime_spirit_pet", "Aqua Slime Spirit Pet", "slime_bounce", "MOB"),
        ("starlight_fairy_companion_hybrid", "Starlight Fairy Companion", "starburst_flutter", "MOB"),
        ("plushie_snow_fox_chibi", "Plushie Snow Fox", "elastic_hop", "MOB"),
        ("seraphim_archangel_wings_ornate", "Seraphim Archangel Wings", "radiant_flap", "ITEM"),
        ("kitsune_spirit_mask", "Kitsune Spirit Mask", "spirit_gleam", "ITEM"),
        ("obsidian_oni_mask", "Obsidian Oni Mask", "war_glare", "ITEM"),
    ]
    for aid, title, skill, ptype in pets_cosmetics:
        entries.append(
            {
                "asset_id": aid,
                "family": "pets_mounts_cosmetics",
                "title": title,
                "action_label": skill,
                "preview_type": ptype,
                "summary": f"CosmeticsCore and ModelEngine companion/wearable featuring {skill}.",
            }
        )

    ui_packs = [
        ("ornate_forge_chest_gui", "Ornate Forge Chest GUI", "gui_preview"),
        ("mmorpg_bossbar_skill_hud", "MMORPG BossBar & Skill HUD", "hud_preview"),
        ("pixel_rank_badges_pack", "Pixel Rank Badges Pack", "ranks_preview"),
    ]
    for aid, title, skill in ui_packs:
        entries.append(
            {
                "asset_id": aid,
                "family": "gui_hud_fonts",
                "title": title,
                "action_label": skill,
                "preview_type": "ITEM",
                "summary": "Custom negative-space bitmap UI overlay pack compatible with Nexo and MythicHUD.",
            }
        )

    for kfx in DEFAULT_KILL_EFFECTS:
        entries.append(
            {
                "asset_id": kfx.effect_id,
                "family": "kill_effects",
                "title": kfx.display_name,
                "action_label": "spawn",
                "preview_type": "MOB",
                "summary": kfx.summary,
            }
        )

    for scene in DEFAULT_SCENES:
        entries.append(
            {
                "asset_id": scene.scene_id,
                "family": "scenes",
                "title": scene.display_name,
                "action_label": scene.interact_anim,
                "preview_type": "MOB",
                "summary": scene.summary,
            }
        )

    return entries


# ---------------------------------------------------------------------------
# YAML / JSON Serialization & File Emission Helpers
# ---------------------------------------------------------------------------


def _dump_yaml(data: Any) -> str:
    """Serialize data to strict ASCII-safe YAML verified by yaml.safe_load."""
    return yaml.safe_dump(
        data,
        sort_keys=False,
        allow_unicode=False,
        default_flow_style=False,
        width=120,
    )


def _dump_json(data: Any) -> str:
    """Serialize data to strict ASCII JSON."""
    return json.dumps(data, indent=2, ensure_ascii=True) + "\n"


def _emit_docs(
    out_dir: Optional[Path | str],
    yaml_docs: Mapping[str, Any],
    json_docs: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Optionally write YAML/JSON documents to disk and validate every payload."""
    written_files: List[Dict[str, Any]] = []
    rendered_yaml: Dict[str, str] = {}
    rendered_json: Dict[str, str] = {}
    root = Path(out_dir) if out_dir is not None else None

    for rel_path, payload in yaml_docs.items():
        text = _dump_yaml(payload)
        parsed = yaml.safe_load(text)
        if parsed is None:
            raise ValueError(f"Generated empty YAML document for {rel_path}")
        rendered_yaml[rel_path] = text
        if root is not None:
            target = root / rel_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
            written_files.append(
                {
                    "rel_path": rel_path,
                    "abs_path": str(target),
                    "format": "yaml",
                    "lines": len(text.splitlines()),
                    "bytes": len(text.encode("utf-8")),
                    "valid": True,
                }
            )

    for rel_path, payload in (json_docs or {}).items():
        text = _dump_json(payload)
        json.loads(text)
        rendered_json[rel_path] = text
        if root is not None:
            target = root / rel_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
            written_files.append(
                {
                    "rel_path": rel_path,
                    "abs_path": str(target),
                    "format": "json",
                    "lines": len(text.splitlines()),
                    "bytes": len(text.encode("utf-8")),
                    "valid": True,
                }
            )

    return {
        "yaml_docs": dict(yaml_docs),
        "json_docs": dict(json_docs or {}),
        "rendered_yaml": rendered_yaml,
        "rendered_json": rendered_json,
        "files": written_files,
    }


def _to_pascal(slug: str) -> str:
    return "".join(part.capitalize() for part in slug.replace("-", "_").split("_") if part)


# ---------------------------------------------------------------------------
# 1. Kill Effects Runtime Compiler
# ---------------------------------------------------------------------------


def compile_killeffects_suite(
    out_dir: Optional[Path | str] = None,
    effects: Optional[Sequence[KillEffectSpec]] = None,
    namespace: str = DEFAULT_NAMESPACE,
) -> Dict[str, Any]:
    """Compile MythicMobs, Nexo 1.28, ItemsAdder, DeluxeMenus, and sound configs for Kill Effects."""
    specs = list(effects) if effects is not None else list(DEFAULT_KILL_EFFECTS)

    mobs_doc: Dict[str, Any] = {}
    skills_doc: Dict[str, Any] = {}
    items_doc: Dict[str, Any] = {}
    nexo_scrolls_doc: Dict[str, Any] = {}
    ia_scrolls_doc: Dict[str, Any] = {
        "info": {"namespace": namespace},
        "items": {},
    }
    sounds_json: Dict[str, Any] = {}
    selector_items: Dict[str, Any] = {}

    priority_skills: List[str] = []

    items_doc["OmniKillEffect-Main"] = {
        "Id": "NETHERITE_SWORD",
        "Display": "<gold>OmniStudio Kill-Effect Channel Blade",
        "Lore": [
            "<gray>Bind any OmniStudio Kill Effect Scroll to this blade.",
            "<gray>Supports PvP player kills and optional PvE finishers.",
        ],
        "NBT": {
            "MYTHIC_TYPE": "OmniKillEffect-Main",
            "KFX-Mergeable": "True",
            "KillEffect": "Enable",
            "KillEffect-Type": "UNDEFINED",
        },
        "Skills": [
            "skill{s=OmniKFX-Priority} @trigger ~onPlayerKill",
            "skill{s=OmniKFX-PvE-Tag} @trigger ~onAttack",
            "skill{s=OmniKFX-PvE-Tag} @trigger ~onBowHit",
        ],
    }

    items_doc["OmniKillEffect-UnbindScroll"] = {
        "Id": "PAPER",
        "Display": "<red>Kill Effect Unbinding Scroll",
        "Model": 71099,
        "Lore": [
            "<gray>Right-click twice within 3 seconds while holding a bound weapon",
            "<gray>to clear KillEffect NBT keys back to UNDEFINED.",
        ],
        "Skills": [
            "skill{s=OmniKFX-UnbindFlow} @self ~onUse",
        ],
    }

    for idx, spec in enumerate(specs):
        mob_id = f"OmniKFX_{_to_pascal(spec.effect_id)}"
        dispatch_skill = f"OmniKFX-Dispatch-{_to_pascal(spec.effect_id)}"
        scroll_id = f"kfx_scroll_{spec.effect_id}"

        mobs_doc[mob_id] = {
            "Type": "ARMOR_STAND",
            "Display": spec.display_name,
            "Options": {
                "Invisible": True,
                "Invincible": True,
                "Marker": True,
                "Silent": True,
                "NoGravity": True,
                "Despawn": True,
                "Collidable": False,
            },
            "Skills": [
                f"model{{mid={spec.effect_id};drive=false;sync=true}} @self ~onSpawn",
                'setvariable{var=caster.dead_username;value="<target.uuid>";type=STRING} @Owner ~onSpawn',
                "modelplayerskin{uuid=<caster.var.dead_username>;sync=true} @self ~onSpawn",
                f"state{{mid={spec.effect_id};s=spawn;li=0;lo=0}} @self ~onSpawn",
                f"sound{{s={namespace}:{spec.sound_slug};v=3.0;p=1.0}} @self ~onSpawn",
                "effect:blockmask{m=light;r=0;d=40;onlyair=true;noair=false} @selflocation{y=1} ~onSpawn",
                "leap{v=1;delay=1} @Forward{f=1} ~onSpawn",
                (
                    f"effect:particles{{p={spec.particle};a=14;hs=0.35;vs=0.35;s=0.04;delay=8}} "
                    f"@ModelPart{{mid={spec.effect_id};p={spec.vfx_bone};em=true}} ~onSpawn"
                ),
                f"hide{{delay={spec.hide_ticks}}} @world ~onSpawn",
                f"remove{{delay={spec.remove_ticks}}} @self ~onSpawn",
            ],
        }

        skills_doc[dispatch_skill] = {
            "Conditions": [
                f'nbt{{k=KillEffect-Type;v={spec.effect_id}}} true',
            ],
            "Skills": [
                f"sudoskill{{s=[- summon{{sio=true;m={mob_id}}} @self]}} @trigger",
            ],
        }

        priority_skills.append(f"skill{{s={dispatch_skill}}} @trigger")

        items_doc[scroll_id] = {
            "Id": "PAPER",
            "Model": spec.custom_model_data,
            "Display": f"<gold>Kill Effect Scroll: <white>{spec.display_name}",
            "Lore": [
                f"<gray>Archetype: <white>{spec.archetype}",
                f"<gray>{spec.summary}",
                "<yellow>Use in offhand or anvil scroll station to bind KillEffect-Type.",
            ],
            "NBT": {
                "MYTHIC_TYPE": scroll_id,
                "KillEffect": "Enable",
                "KillEffect-Type": spec.effect_id,
                "StackModifier": "minecraft:setcount_a1",
            },
            "Skills": [
                f'command{{c="item modify entity <caster.name> weapon.mainhand minecraft:setcount_a1"}} @self ~onUse',
                f'message{{m="<green>Bound kill effect {spec.display_name} to your weapon."}} @self ~onUse',
            ],
        }

        nexo_scrolls_doc[scroll_id] = {
            "itemname": f"<gold>Kill Effect Scroll: <white>{spec.display_name}",
            "material": "PAPER",
            "lore": [
                f"<gray>Archetype: <white>{spec.archetype}",
                f"<gray>{spec.summary}",
                "<gray>Right-click to bind to a compatible weapon.",
            ],
            "Pack": {
                "model": f"{namespace}:item/{scroll_id}",
                "texture": f"{namespace}:item/{scroll_id}",
                "custom_model_data": spec.custom_model_data,
            },
            "Components": {
                "item_model": f"{namespace}:{scroll_id}",
            },
            "Mechanics": {
                "commands": {
                    "right_click": {
                        "player_commands": [
                            f"omnikfx bind {spec.effect_id}",
                        ],
                        "cooldown": 20,
                    }
                }
            },
        }

        ia_scrolls_doc["items"][scroll_id] = {
            "display_name": f"&6Kill Effect Scroll: &f{spec.display_name}",
            "permission": f"omnisamp.kfx.{spec.effect_id}",
            "resource": {
                "material": "PAPER",
                "generate": False,
                "model_path": f"{namespace}:item/{scroll_id}",
                "model_id": spec.custom_model_data,
            },
            "lore": [
                f"&7Archetype: &f{spec.archetype}",
                f"&7{spec.summary}",
                "&eRight-click to bind to your held weapon.",
            ],
            "events": {
                "interact": {
                    "right": {
                        "execute_commands": {
                            "bind_kfx": {
                                "command": f"omnikfx bind {spec.effect_id}",
                                "as_console": False,
                            }
                        }
                    }
                }
            },
        }

        sounds_json[spec.sound_slug] = {
            "category": "master",
            "subtitle": f"subtitles.{namespace}.{spec.sound_slug}",
            "sounds": [
                {
                    "name": f"{namespace}:kfx/{spec.effect_id}",
                    "stream": False,
                    "volume": 1.0,
                    "pitch": 1.0,
                }
            ],
        }

        slot = 10 + idx + (2 if idx >= 3 else 0)
        selector_items[f"kfx_slot_{idx + 1}"] = {
            "material": f"nexo-{scroll_id}",
            "slot": slot,
            "display_name": f"&6{spec.display_name}",
            "lore": [
                f"&7Archetype: &f{spec.archetype}",
                f"&7{spec.summary}",
                "&aClick to equip this Kill Effect.",
            ],
            "left_click_commands": [
                f"[player] omnikfx select {spec.effect_id}",
                "[sound] UI_BUTTON_CLICK 1 1.2",
                "[close]",
            ],
        }

    skills_doc["OmniKFX-Priority"] = {
        "Conditions": [
            'nbt{k=KillEffect;v=Enable} true',
        ],
        "Skills": priority_skills,
    }

    skills_doc["OmniKFX-PvE-Tag"] = {
        "TargetConditions": [
            "isplayer false",
        ],
        "Skills": [
            "onDeath{onDeathSkill=OmniKFX-Priority;aura=KillEffect;d=2;i=1} @trigger",
        ],
    }

    skills_doc["OmniKFX-UnbindFlow"] = {
        "Skills": [
            "skill{s=OmniKFX-UnbindConfirmApply} @self",
            "skill{s=OmniKFX-UnbindPrime} @self",
        ],
    }

    skills_doc["OmniKFX-UnbindPrime"] = {
        "Conditions": [
            "hasaura{a=UnbindingScrollConfirm} false",
        ],
        "Skills": [
            "aura{auraName=UnbindingScrollConfirm;d=60;i=1} @self",
            'message{m="<yellow>Right-click again within 3 seconds to unbind your Kill Effect."} @self',
        ],
    }

    skills_doc["OmniKFX-UnbindConfirmApply"] = {
        "Conditions": [
            "hasaura{a=UnbindingScrollConfirm} true",
        ],
        "Skills": [
            "auraremove{aura=UnbindingScrollConfirm} @self",
            'command{c="omnikfx unbind <caster.name>"} @self',
            'message{m="<green>Kill Effect unbound and NBT keys reset to UNDEFINED."} @self',
        ],
    }

    selector_menu = {
        "menu_title": f":offset_-8::kfx_selector_bg: &8Kill Effect Selector",
        "open_command": ["killeffects", "kfx"],
        "size": 27,
        "open_requirement": {
            "requirements": {
                "perm": {
                    "type": "has permission",
                    "permission": "omnisamp.kfx.menu",
                }
            }
        },
        "items": selector_items,
    }

    setcount_modifier = {
        "function": "minecraft:set_count",
        "count": 1,
        "add": False,
    }

    yaml_docs = {
        "KillEffects/MythicMobs/mobs_killeffects.yml": mobs_doc,
        "KillEffects/MythicMobs/skills_killeffects.yml": skills_doc,
        "KillEffects/MythicMobs/items_killeffects.yml": items_doc,
        "KillEffects/Nexo/kfx_scrolls.yml": nexo_scrolls_doc,
        "KillEffects/ItemsAdder/kfx_scrolls.yml": ia_scrolls_doc,
        "KillEffects/DeluxeMenus/kfx_selector.yml": selector_menu,
    }
    json_docs = {
        "KillEffects/sounds.json": sounds_json,
        "KillEffects/datapack/data/minecraft/item_modifier/setcount_a1.json": setcount_modifier,
    }

    result = _emit_docs(out_dir, yaml_docs, json_docs)
    result["effects"] = [s.effect_id for s in specs]
    return result


# ---------------------------------------------------------------------------
# 2. 3D Multi-Actor Scenes, Modular Cosmetics & Class-Select Podium Compiler
# ---------------------------------------------------------------------------


def compile_scenes_and_cosmetics_suite(
    out_dir: Optional[Path | str] = None,
    scenes: Optional[Sequence[SceneSpec]] = None,
    namespace: str = DEFAULT_NAMESPACE,
) -> Dict[str, Any]:
    """Compile MythicMobs + MEG R4.2.0 scenes, DeluxeMenus Scene Editor, and Class-Select Podium."""
    specs = list(scenes) if scenes is not None else list(DEFAULT_SCENES)

    mobs_doc: Dict[str, Any] = {}
    skills_doc: Dict[str, Any] = {}

    for spec in specs:
        mob_id = f"OmniScene_{_to_pascal(spec.scene_id)}"
        interact_skill = f"OmniScene-Interact-{_to_pascal(spec.scene_id)}"
        admin_skill = f"OmniScene-AdminEdit-{_to_pascal(spec.scene_id)}"
        onload_skills: List[str] = [
            f"model{{mid={spec.scene_id};drive=false;nametag=false}} @self ~onLoad",
            (
                f"remapmodel{{m={spec.scene_id};"
                f"n=<global.var.skin<caster.uuid>|{spec.default_skin}>;delay=10}} @self ~onLoad"
            ),
        ]
        for slot_name in CANONICAL_CHANGEPART_SLOTS:
            onload_skills.append(
                f"changepart{{m={spec.scene_id};pid={slot_name};"
                f"nm=<global.var.{slot_name}<caster.uuid>>;npid={slot_name};delay=12}} @self ~onLoad"
            )

        scene_skills = list(onload_skills)
        scene_skills.extend(
            [
                f"skill{{s={interact_skill}}} @trigger ~onInteract",
                f"skill{{s={admin_skill}}} @trigger ~onInteract",
                "sudoskill{s=OmniScene-ProximityWave} @PIR{r=4} ~onTimer:20",
            ]
        )

        mobs_doc[mob_id] = {
            "Type": "PIG",
            "Display": spec.display_name,
            "Options": {
                "Invincible": True,
                "Collidable": False,
                "MovementSpeed": 0.0,
                "Silent": True,
                "Despawn": "persistent",
                "NoAI": False,
                "PreventOtherDrops": True,
            },
            "AIGoalSelectors": ["clear"],
            "AITargetSelectors": ["clear"],
            "ModelMetadata": {
                "model_id": spec.scene_id,
                "multi_actor": spec.is_multi_actor,
                "seat_bones": list(spec.seat_bones),
                "hitbox_bones": list(spec.hitbox_bones),
                "segment_bones": list(spec.segment_bones),
                "cosmetic_slots": list(CANONICAL_CHANGEPART_SLOTS),
            },
            "Skills": scene_skills,
        }

        primary_seat = spec.seat_bones[0] if spec.seat_bones else "p_seat1"
        skills_doc[interact_skill] = {
            "Conditions": [
                "crouching false",
            ],
            "Skills": [
                f"setStance{{stance={spec.interact_anim}}} @self",
                f"state{{mid={spec.scene_id};s={spec.interact_anim};li=5;lo=5}} @self",
                f"defaultstate{{m={spec.scene_id};t=idle;s={spec.idle_stance_anim}}} @self",
                (
                    f"effect:particles{{p={spec.particle};a=8;hs=0.25;vs=0.25;s=0.02}} "
                    f"@ModelPart{{mid={spec.scene_id};p={spec.particle_bone};em=true}}"
                ),
                f"sound{{s={namespace}:scenes.{spec.scene_id}_interact;v=1.2;p=1.0}} @self",
                f"mountmodel{{mid={spec.scene_id};p={primary_seat};driver=false}} @trigger ?stance{{s=sit_ready}}",
            ],
        }

        skills_doc[admin_skill] = {
            "Conditions": [
                "crouching true",
                "haspermission{p=omnisamp.scenes.admin} true",
            ],
            "Skills": [
                'setvariable{var=global.active_scene_target;value="<caster.uuid>";type=STRING} @self',
                f'setvariable{{var=global.active_scene_model;value="{spec.scene_id}";type=STRING}} @self',
                'command{c="dm open omniscene_edit <trigger.name>"} @self',
            ],
        }

    skills_doc["OmniScene-ProximityWave"] = {
        "Conditions": [
            "hasaura{a=OmniSceneWaveCooldown} false",
        ],
        "Skills": [
            "aura{auraName=OmniSceneWaveCooldown;d=100;i=1} @self",
            "state{mid=<caster.var.scene_model|sakura_lantern_tavern_scene>;s=wave;li=4;lo=4} @self",
        ],
    }

    skills_doc["OmniScene-ApplyCosmeticSlot"] = {
        "Skills": [
            (
                "changepart{m=<global.var.active_scene_model>;"
                "pid=<global.var.active_cosmetic_slot>;"
                "nm=<global.var.active_cosmetic_model>;"
                "npid=<global.var.active_cosmetic_slot>} @self"
            ),
        ],
    }

    editor_items: Dict[str, Any] = {
        "rotate_left": {
            "material": "ARROW",
            "slot": 10,
            "display_name": "&eRotate -15 Degrees",
            "left_click_commands": [
                "[console] omniscenes rotate %omniscenes_selected_uuid% -15",
                "[sound] UI_BUTTON_CLICK 1 1.1",
            ],
        },
        "rotate_right": {
            "material": "SPECTRAL_ARROW",
            "slot": 11,
            "display_name": "&eRotate +15 Degrees",
            "left_click_commands": [
                "[console] omniscenes rotate %omniscenes_selected_uuid% 15",
                "[sound] UI_BUTTON_CLICK 1 1.1",
            ],
        },
        "teleport_here": {
            "material": "COMPASS",
            "slot": 12,
            "display_name": "&bTeleport Scene Here",
            "left_click_commands": [
                "[console] omniscenes tphere %omniscenes_selected_uuid% %player_name%",
                "[sound] ENTITY_ENDERMAN_TELEPORT 1 1.2",
            ],
        },
        "skin_picker": {
            "material": "PLAYER_HEAD",
            "slot": 14,
            "display_name": "&6Skin Picker (remapmodel)",
            "lore": [
                "&7Swap 64x64 NPC template skin via ModelEngine remapmodel.",
            ],
            "left_click_commands": [
                "[player] omniscenes skin-menu %omniscenes_selected_uuid%",
            ],
        },
        "stance_selector": {
            "material": "ARMOR_STAND",
            "slot": 15,
            "display_name": "&dAnimation & Stance Selector",
            "left_click_commands": [
                "[player] omniscenes anim-menu %omniscenes_selected_uuid%",
            ],
        },
        "delete_scene": {
            "material": "BARRIER",
            "slot": 16,
            "display_name": "&cDelete Scene",
            "left_click_commands": [
                "[console] omniscenes delete %omniscenes_selected_uuid%",
                "[close]",
            ],
        },
    }

    slot_display_map = {
        "h_hat": ("LEATHER_HELMET", 19, "&fHat Slot (h_hat)"),
        "backpack": ("CHEST", 20, "&fBackpack Slot (backpack)"),
        "right_item": ("IRON_SWORD", 21, "&fRight Hand Slot (right_item)"),
        "left_item": ("SHIELD", 22, "&fLeft Hand Slot (left_item)"),
        "left_pant": ("LEATHER_LEGGINGS", 23, "&fLeft Legwear Slot (left_pant)"),
        "right_pant": ("CHAINMAIL_LEGGINGS", 24, "&fRight Legwear Slot (right_pant)"),
    }
    for slot_id, (mat, gui_slot, label) in slot_display_map.items():
        editor_items[f"cosmetic_{slot_id}"] = {
            "material": mat,
            "slot": gui_slot,
            "display_name": label,
            "lore": [
                f"&7Uses changepart pid={slot_id} persisted on ~onLoad.",
                "&eLeft-click to pick cosmetic, Right-click to reset slot.",
            ],
            "left_click_commands": [
                f"[player] omniscenes cosmetic-menu %omniscenes_selected_uuid% {slot_id}",
            ],
            "right_click_commands": [
                f"[console] omniscenes cosmetic-reset %omniscenes_selected_uuid% {slot_id}",
            ],
        }

    editor_menu = {
        "menu_title": ":offset_-8::scene_editor_bg: &8OmniScenes Admin Editor",
        "open_command": "omniscene_edit",
        "size": 36,
        "open_requirement": {
            "requirements": {
                "admin_perm": {
                    "type": "has permission",
                    "permission": "omnisamp.scenes.admin",
                }
            }
        },
        "items": editor_items,
    }

    podium_stage_doc = {
        "stage-id": "celestial_class_select_podium_scene",
        "namespace": namespace,
        "ui-mode": "AUTO",
        "dual-ui": {
            "primary-pack-hud": {
                "class-select-title": {"texture": f"{namespace}:ui/class_select_title.png", "size": "192x32"},
                "class-card-bg": {"texture": f"{namespace}:ui/class_card_bg.png", "size": "160x96"},
                "skill-list-bg": {"texture": f"{namespace}:ui/skill_list_bg.png", "size": "160x64"},
                "btn-select": {"texture": f"{namespace}:ui/btn_select.png", "size": "96x20"},
                "btn-return": {"texture": f"{namespace}:ui/btn_return.png", "size": "96x20"},
                "arrow-left": {"texture": f"{namespace}:ui/arrow_left.png", "size": "20x20"},
                "arrow-right": {"texture": f"{namespace}:ui/arrow_right.png", "size": "20x20"},
            },
            "confirmation-modal": {
                "native-dialog-min-protocol": "1.21.6",
                "chest-fallback": True,
                "bedrock-geyser-fallback": "CHEST",
                "supports-rp-name-input": True,
                "supports-profile-slots": True,
            },
        },
        "stage-geometry": {
            "podium-radius-blocks": 4.5,
            "podium-elevation-blocks": 0.5,
            "monolith-lateral-offset-blocks": 3.8,
            "portal-forward-offset-blocks": 2.0,
            "portal-width-blocks": 3.0,
            "portal-height-blocks": 4.0,
            "council-semicircle-radius-blocks": 7.5,
        },
        "camera": dict(CLASS_SELECT_CAMERA_CONSTANTS),
        "cinematic-hooks": {
            "letterbox-enabled": True,
            "auto-hide-hud-command": "omnihud hide %player_name% cutscene",
            "restore-hud-command": "omnihud restore %player_name% cutscene",
            "session-recovery-sqlite": "plugins/OmniClassSelect/session_recovery.db",
        },
        "hero-entrances": {
            "beats": ["telegraph", "inFlight", "impact", "shockwave", "aura"],
            "shockwave-duration-ticks": 12,
            "classes": {
                "warrior": {
                    "style-id": "METEOR_SLAM",
                    "entrance-type": "JUMP_DOWN",
                    "drop-height-blocks": 5.0,
                    "shake-bias": 1.4,
                    "palette-rgb": ["255,120,30", "255,220,120"],
                    "animations": ["idle", "sword_swing", "war_cry", "run", "hero_landing"],
                },
                "archer": {
                    "style-id": "SKYFALL_ARROW",
                    "entrance-type": "RUN_IN",
                    "start-right-offset-blocks": 10.0,
                    "run-speed": 0.05,
                    "shake-bias": 0.8,
                    "palette-rgb": ["220,160,30"],
                    "animations": ["idle", "bow_spin", "celebrate", "run", "landing"],
                },
                "mage": {
                    "style-id": "ARCANE_ASCENT",
                    "entrance-type": "TELEPORT",
                    "shake-bias": 1.0,
                    "palette-rgb": ["80,40,220"],
                    "animations": ["idle", "staff_channel", "cast_ultimate", "run", "landing"],
                },
                "rogue": {
                    "style-id": "SHADOW_DASH",
                    "entrance-type": "CUSTOM",
                    "shake-bias": 0.9,
                    "palette-rgb": ["110,45,190"],
                    "animations": ["idle", "shadow_step", "dagger_flurry", "run", "landing"],
                },
                "druid": {
                    "style-id": "NATURE_BLOOM",
                    "entrance-type": "CUSTOM",
                    "shake-bias": 0.7,
                    "palette-rgb": ["34,197,94"],
                    "animations": ["idle", "bloom_cast", "vine_surge", "run", "landing"],
                },
            },
        },
        "outro-cinematic": {
            "total-ticks": 130,
            "total-seconds": 6.5,
            "phases": [
                {
                    "phase": 1,
                    "name": "Victory",
                    "start-tick": 0,
                    "end-tick": 30,
                    "state-lock": "CONFIRMING",
                    "hide-hud": True,
                    "details": "Victory pose animation with class-colored particle burst.",
                },
                {
                    "phase": 2,
                    "name": "Door Rises",
                    "start-tick": 31,
                    "end-tick": 90,
                    "portcullis-columns": 6,
                    "forward-offset-blocks": 2.0,
                    "arch-width": 3.0,
                    "arch-height": 4.0,
                    "fill-particle": "PORTAL",
                    "border-particle": "END_ROD",
                },
                {
                    "phase": 3,
                    "name": "Rush",
                    "start-tick": 91,
                    "end-tick": 115,
                    "easing": "easeInExpo",
                    "details": "Camera accelerates along spline into open portal arch.",
                },
                {
                    "phase": 4,
                    "name": "Threshold Flash",
                    "start-tick": 116,
                    "end-tick": 123,
                    "hold-ticks": 8,
                    "flash-glyph": "\\uE100",
                    "restore-camera-and-hud": True,
                },
            ],
        },
    }

    yaml_docs = {
        "Scenes/MythicMobs/mobs_scenes.yml": mobs_doc,
        "Scenes/MythicMobs/skills_scenes.yml": skills_doc,
        "Scenes/DeluxeMenus/scene_editor.yml": editor_menu,
        "Scenes/ClassSelect/celestial_podium_stage.yml": podium_stage_doc,
    }
    result = _emit_docs(out_dir, yaml_docs)
    result["scenes"] = [s.scene_id for s in specs]
    return result


# ---------------------------------------------------------------------------
# 3. MotionMaker 1.1.0 Kinetic Structure Compiler
# ---------------------------------------------------------------------------


def compile_motionmaker_structures(
    out_dir: Optional[Path | str] = None,
    structures: Optional[Sequence[Mapping[str, Any]]] = None,
    namespace: str = DEFAULT_NAMESPACE,
) -> Dict[str, Any]:
    """Compile authentic MotionMaker 1.1.0 (net.mcmakers.plugins.motionmaker) config and machines."""
    config_doc = {
        "schema-package": "net.mcmakers.plugins.motionmaker",
        "api-version": "1.21",
        "motion-command": "motion",
        "enable-dialog-menus": True,
        "dialog-fallback-mode": "CHEST",
        "performance-budgets": {
            "machine-blocks-maximum": 2000,
            "maximum-simultaneous-playbacks": 50,
            "maximum-moving-blocks": 10000,
            "copies-per-owner-maximum": 64,
            "allow-unturnable-blocks": False,
        },
        "camera-subsystem": {
            "default-driver": "DisplayCameraDriver",
            "supported-drivers": [
                "CameraDriver",
                "DisplayCameraDriver",
                "PacketCameraDriver",
                "TeleportCameraDriver",
            ],
            "spectator-guard": True,
        },
    }

    default_machines: List[Dict[str, Any]] = [
        {
            "id": "dungeon_vault_double_gate",
            "displayName": "Dungeon Vault Double Gate",
            "folder": "dungeons",
            "engine": "HingeEngine",
            "type": "TURNING",
            "kind": "WORLD",
            "origin": {"world": "omnisamp_dungeon", "x": 120, "y": 64, "z": -40},
            "pivot": {"x": 120.0, "y": 64.0, "z": -40.0},
            "axis": "Y",
            "angleDegrees": 105.0,
            "speed": 1.6,
            "curve": "EASE_IN_OUT_CUBIC",
            "friction": 0.05,
            "carryRiders": False,
            "solid": True,
            "crush": "STOP",
            "hit": "PUSH",
            "hurtHearts": 0.0,
            "hurtEverySeconds": 1.0,
            "knockback": 0.45,
            "contactTargets": ["PLAYERS", "MOBS"],
            "hitSound": f"{namespace}:dungeon.heavy_gate_swing",
            "rearmSeconds": 8.0,
            "once": False,
            "redstone": "EDGE_TRIGGER",
            "presence": "HOLDS",
            "ignoredWhileMoving": True,
            "triggerPermission": "omnisamp.dungeon.enter",
            "proximity": {"enabled": True, "radius": 4.5},
            "zones": [{"name": "gate_threshold", "radius": 5.0}],
            "poweredTriggers": ["dungeon_lock_pedestal"],
            "arrivalCommand": "omnihud restore %player_name% cutscene",
            "waypoints": [],
            "namedStates": {"CLOSED": 0.0, "OPEN": 105.0},
            "cues": [
                {"at": 0.0, "command": "omnihud hide %player_name% cutscene"},
                {"at": 0.15, "sound": "minecraft:block.iron_door.open"},
            ],
            "timing": {"durationTicks": 50, "holdTicks": 80},
            "endMode": "BACK_AFTER",
        },
        {
            "id": "dungeon_portcullis_gate",
            "displayName": "Dungeon Portcullis Gate",
            "folder": "dungeons",
            "engine": "SlideEngine",
            "type": "SLIDING",
            "kind": "ROOM",
            "origin": {"world": "omnisamp_dungeon", "x": 120, "y": 64, "z": -36},
            "pivot": {"x": 120.0, "y": 64.0, "z": -36.0},
            "axis": "Y",
            "distanceBlocks": 4.0,
            "speed": 2.2,
            "curve": "EASE_OUT_QUAD",
            "friction": 0.02,
            "carryRiders": True,
            "solid": True,
            "crush": "HURT",
            "hit": "HURT",
            "hurtHearts": 2.0,
            "hurtEverySeconds": 0.75,
            "knockback": 0.35,
            "contactTargets": ["PLAYERS", "MOBS"],
            "hitSound": "minecraft:block.anvil.land",
            "rearmSeconds": 4.0,
            "once": False,
            "redstone": "LEVEL_HOLD",
            "presence": "NEXT_MOVE",
            "ignoredWhileMoving": True,
            "triggerPermission": "omnisamp.dungeon.gate",
            "proximity": {"enabled": False, "radius": 0.0},
            "zones": [{"name": "portcullis_arch", "radius": 3.0}],
            "poweredTriggers": ["portcullis_lever"],
            "arrivalCommand": "playsound minecraft:block.chain.break master @a ~ ~ ~ 1 0.8",
            "waypoints": [],
            "namedStates": {"LOWERED": 0.0, "RAISED": 4.0},
            "cues": [{"at": 0.0, "sound": "minecraft:block.chain.place"}],
            "timing": {"durationTicks": 35, "holdTicks": 40},
            "endMode": "BACK_ON_NEXT",
        },
        {
            "id": "celestial_runestone_portal_rings",
            "displayName": "Celestial Runestone Portal Rings",
            "folder": "portals",
            "engine": "SpinEngine",
            "type": "TURNING",
            "kind": "ANCHORED",
            "origin": {"world": "omnisamp_hub", "x": 0, "y": 72, "z": 32},
            "pivot": {"x": 0.5, "y": 74.5, "z": 32.5},
            "axis": "Z",
            "rpm": 12.0,
            "speed": 1.0,
            "curve": "LINEAR",
            "friction": 0.0,
            "carryRiders": False,
            "solid": False,
            "crush": "STOP",
            "hit": "PUSH",
            "hurtHearts": 0.0,
            "hurtEverySeconds": 1.0,
            "knockback": 0.1,
            "contactTargets": ["PLAYERS"],
            "hitSound": f"{namespace}:portal.runestone_hum",
            "rearmSeconds": 0.0,
            "once": False,
            "redstone": "ALWAYS_ACTIVE",
            "presence": "HOLDS",
            "ignoredWhileMoving": False,
            "triggerPermission": "omnisamp.portal.view",
            "proximity": {"enabled": True, "radius": 24.0},
            "zones": [{"name": "runestone_ring_zone", "radius": 6.0}],
            "poweredTriggers": [],
            "arrivalCommand": "",
            "waypoints": [],
            "namedStates": {"ACTIVE_SPIN": 360.0},
            "cues": [{"at": 0.5, "particle": "END_ROD"}],
            "timing": {"durationTicks": 100, "holdTicks": 0},
            "endMode": "LOOP",
        },
        {
            "id": "class_select_astrolabe_orrery",
            "displayName": "Class-Select Astrolabe Orrery",
            "folder": "class_select",
            "engine": "OrbitEngine",
            "type": "MOVING",
            "kind": "ANCHORED",
            "origin": {"world": "omnisamp_class_stage", "x": 0, "y": 68, "z": 4},
            "pivot": {"x": 0.5, "y": 69.5, "z": 4.5},
            "axis": "Y",
            "orbitRadius": 4.5,
            "speed": 0.9,
            "curve": "LINEAR",
            "friction": 0.0,
            "carryRiders": False,
            "solid": False,
            "crush": "STOP",
            "hit": "PUSH",
            "hurtHearts": 0.0,
            "hurtEverySeconds": 1.0,
            "knockback": 0.0,
            "contactTargets": [],
            "hitSound": "minecraft:block.amethyst_block.chime",
            "rearmSeconds": 0.0,
            "once": False,
            "redstone": "ALWAYS_ACTIVE",
            "presence": "HOLDS",
            "ignoredWhileMoving": False,
            "triggerPermission": "omnisamp.classselect.view",
            "proximity": {"enabled": True, "radius": 18.0},
            "zones": [{"name": "podium_ring", "radius": 5.0}],
            "poweredTriggers": [],
            "arrivalCommand": "",
            "waypoints": [],
            "namedStates": {"ORBIT": 360.0},
            "cues": [{"at": 0.25, "particle": "ENCHANT"}],
            "timing": {"durationTicks": 200, "holdTicks": 0},
            "endMode": "LOOP",
        },
        {
            "id": "arcane_floating_platform",
            "displayName": "Arcane Floating Platform",
            "folder": "sanctum",
            "engine": "OscillateEngine",
            "type": "SLIDING",
            "kind": "WORLD",
            "origin": {"world": "omnisamp_hub", "x": -24, "y": 70, "z": 18},
            "pivot": {"x": -24.0, "y": 70.0, "z": 18.0},
            "axis": "Y",
            "amplitudeBlocks": 3.5,
            "speed": 0.85,
            "curve": "EASE_IN_OUT_SINE",
            "friction": 0.1,
            "carryRiders": True,
            "solid": True,
            "crush": "STOP",
            "hit": "PUSH",
            "hurtHearts": 0.0,
            "hurtEverySeconds": 1.0,
            "knockback": 0.2,
            "contactTargets": ["PLAYERS"],
            "hitSound": "minecraft:block.amethyst_cluster.step",
            "rearmSeconds": 0.0,
            "once": False,
            "redstone": "ALWAYS_ACTIVE",
            "presence": "HOLDS",
            "ignoredWhileMoving": False,
            "triggerPermission": "omnisamp.sanctum.ride",
            "proximity": {"enabled": True, "radius": 16.0},
            "zones": [{"name": "platform_deck", "radius": 3.5}],
            "poweredTriggers": [],
            "arrivalCommand": "",
            "waypoints": [],
            "namedStates": {"LOW": -3.5, "HIGH": 3.5},
            "cues": [],
            "timing": {"durationTicks": 120, "holdTicks": 10},
            "endMode": "LOOP",
        },
        {
            "id": "sanctum_skybridge_ferry",
            "displayName": "Sanctum Skybridge Ferry",
            "folder": "sanctum",
            "engine": "PathEngine",
            "type": "MOVING",
            "kind": "WORLD",
            "origin": {"world": "omnisamp_hub", "x": 16, "y": 74, "z": 12},
            "pivot": {"x": 16.0, "y": 74.0, "z": 12.0},
            "axis": "X",
            "speed": 1.8,
            "curve": "EASE_IN_OUT_QUAD",
            "friction": 0.08,
            "carryRiders": True,
            "solid": True,
            "crush": "STOP",
            "hit": "PUSH",
            "hurtHearts": 0.0,
            "hurtEverySeconds": 1.0,
            "knockback": 0.25,
            "contactTargets": ["PLAYERS"],
            "hitSound": "minecraft:block.beacon.ambient",
            "rearmSeconds": 3.0,
            "once": False,
            "redstone": "EDGE_TRIGGER",
            "presence": "NEXT_MOVE",
            "ignoredWhileMoving": True,
            "triggerPermission": "omnisamp.sanctum.ferry",
            "proximity": {"enabled": True, "radius": 4.0},
            "zones": [{"name": "dock_west", "radius": 4.0}, {"name": "dock_east", "radius": 4.0}],
            "poweredTriggers": ["ferry_call_stone"],
            "arrivalCommand": "title @p actionbar {\"text\":\"Arrived at Sanctum Spire\",\"color\":\"gold\"}",
            "waypoints": [
                {"x": 16.0, "y": 74.0, "z": 12.0, "pauseTicks": 40},
                {"x": 28.0, "y": 76.0, "z": 12.0, "pauseTicks": 0},
                {"x": 42.0, "y": 78.0, "z": 18.0, "pauseTicks": 60},
            ],
            "namedStates": {"DOCK_WEST": 0, "MIDSPAN": 1, "DOCK_EAST": 2},
            "cues": [
                {"at": 0.0, "sound": "minecraft:block.beacon.activate"},
                {"at": 1.0, "sound": "minecraft:block.beacon.deactivate"},
            ],
            "timing": {"durationTicks": 160, "holdTicks": 60},
            "endMode": "STAY",
        },
    ]

    machines_list = [dict(m) for m in structures] if structures is not None else default_machines
    machines_doc = {
        "machines": {m["id"]: m for m in machines_list},
    }

    yaml_docs = {
        "MotionMaker/config.yml": config_doc,
        "MotionMaker/machines/omnistudio_kinetic_structures.yml": machines_doc,
    }
    result = _emit_docs(out_dir, yaml_docs)
    result["machines"] = [m["id"] for m in machines_list]
    result["engines"] = sorted({m.get("engine", "") for m in machines_list})
    return result


# ---------------------------------------------------------------------------
# 4. CosmeticsCore 1.3.13 Wardrobe & Cosmetics Compiler
# ---------------------------------------------------------------------------


def compile_cosmeticscore_pack(
    out_dir: Optional[Path | str] = None,
    cosmetics: Optional[Sequence[Mapping[str, Any]]] = None,
    namespace: str = DEFAULT_NAMESPACE,
) -> Dict[str, Any]:
    """Compile CosmeticsCore 1.3.13 wardrobe room and wearable/balloon cosmetic configs."""
    config_doc = {
        "schema-package": "dev.lone.cosmeticscore",
        "wardrobe_room": {
            "enabled": True,
            "camera": {
                "hide_actionbar_texts": True,
                "use_invisibility_potion": True,
                "rotation": {
                    "manual": {"step": 15.0},
                    "auto": {
                        "direction": "RIGHT",
                        "step": 1.5,
                        "pause_ticks_on_manual_rotation": 40,
                    },
                },
                "zoom": {"enabled": True, "min": 1.8},
                "fade_effect": True,
                "location": {
                    "world": "omnisamp_hub",
                    "x": 0.5,
                    "y": 66.2,
                    "z": 5.5,
                    "yaw": 180.0,
                    "pitch": 6.0,
                },
            },
            "mannequin": {
                "location": {
                    "world": "omnisamp_hub",
                    "x": 0.5,
                    "y": 65.0,
                    "z": 0.5,
                    "yaw": 0.0,
                    "pitch": 0.0,
                }
            },
            "teleport_area": {
                "enter": {
                    "pos1": {"world": "omnisamp_hub", "x": -3, "y": 64, "z": -3},
                    "pos2": {"world": "omnisamp_hub", "x": 4, "y": 70, "z": 4},
                },
                "exit_location": {
                    "world": "omnisamp_hub",
                    "x": 0.5,
                    "y": 65.0,
                    "z": 10.5,
                    "yaw": 0.0,
                    "pitch": 0.0,
                },
            },
            "gui_cursors": {
                "cursor_default": f"{namespace}:wardrobe_cursor_default",
                "cursor_rotate": f"{namespace}:wardrobe_cursor_rotate",
                "cursor_pointer": f"{namespace}:wardrobe_cursor_pointer",
                "dyeing_pointer": f"{namespace}:wardrobe_dyeing_pointer",
                "tutorial_gui": f"{namespace}:wardrobe_tutorial_gui",
                "tutorial_gui_checked": f"{namespace}:wardrobe_tutorial_gui_checked",
            },
            "slot_rgb_states": dict(COSMETICSCORE_SLOT_RGB_STATES),
        },
        "storage": {
            "file": {"enabled": True},
            "mysql": {
                "enabled": False,
                "url": "jdbc:mysql://127.0.0.1:3306/omnisamp",
                "username": "omnisamp",
                "password": "CHANGE_ME",
                "table": "omnisamp_cosmeticscore",
            },
        },
        "permissions": [
            "cosmeticscore.user.command.wardrobe",
            "cosmeticscore.user.command.dye",
            "cosmeticscore.user.command.cosmetics",
            "cosmeticscore.admin.command.cosmetics",
            "cosmeticscore.admin.command.cosmeticsconfig",
            "cosmeticscore.user.auto_hide_elytra",
        ],
    }

    default_cosmetics: List[Dict[str, Any]] = [
        {
            "id": "kitsune_spirit_mask",
            "type": "HAT",
            "display_name": "Kitsune Spirit Mask",
            "permission": "omnisamp.cosmetic.kitsune_spirit_mask",
            "item": f"{namespace}:kitsune_spirit_mask",
            "dyeable": True,
            "default_color": "#F8FAFC",
            "equip_sound": f"{namespace}:cosmetics.mask_equip",
        },
        {
            "id": "obsidian_oni_mask",
            "type": "HAT",
            "display_name": "Obsidian Oni Mask",
            "permission": "omnisamp.cosmetic.obsidian_oni_mask",
            "item": f"{namespace}:obsidian_oni_mask",
            "dyeable": False,
            "default_color": "#DC2626",
            "equip_sound": f"{namespace}:cosmetics.mask_equip",
        },
        {
            "id": "valkyrie_seraph_wings",
            "type": "BODY_ITEM",
            "display_name": "Valkyrie Seraph Wings",
            "permission": "omnisamp.cosmetic.valkyrie_seraph_wings",
            "item": f"{namespace}:valkyrie_seraph_wings",
            "slot": "BACK",
            "auto_hide_elytra": True,
            "dyeable": True,
            "default_color": "#FDE68A",
            "equip_sound": f"{namespace}:magic.seraph_wing_whoosh",
        },
        {
            "id": "wayfarer_adventurer_backpack",
            "type": "BODY_ITEM",
            "display_name": "Wayfarer Adventurer Backpack",
            "permission": "omnisamp.cosmetic.wayfarer_adventurer_backpack",
            "item": f"{namespace}:wayfarer_adventurer_backpack",
            "slot": "BACK",
            "auto_hide_elytra": True,
            "dyeable": True,
            "default_color": "#92400E",
            "equip_sound": f"{namespace}:cosmetics.backpack_strap",
        },
        {
            "id": "seraphim_archangel_wings_ornate",
            "type": "BODY_ENTITY_ITEMSADDER",
            "display_name": "Seraphim Archangel Wings",
            "permission": "omnisamp.cosmetic.seraphim_archangel_wings_ornate",
            "entity_model": f"{namespace}:seraphim_archangel_wings_ornate",
            "idle_animation": "radiant_flap",
            "auto_hide_elytra": True,
            "equip_sound": f"{namespace}:magic.seraph_wing_whoosh",
        },
        {
            "id": "aqua_slime_spirit_balloon",
            "type": "BALLOON",
            "display_name": "Aqua Slime Spirit Balloon",
            "permission": "omnisamp.cosmetic.aqua_slime_spirit_balloon",
            "item": f"{namespace}:aqua_slime_spirit_pet",
            "leash_length": 2.4,
            "float_height": 2.1,
            "equip_sound": f"{namespace}:pets.slime_pop",
        },
        {
            "id": "plushie_snow_fox_balloon",
            "type": "BALLOON_ENTITY_ITEMSADDER",
            "display_name": "Plushie Snow Fox Companion",
            "permission": "omnisamp.cosmetic.plushie_snow_fox_balloon",
            "entity_model": f"{namespace}:plushie_snow_fox_chibi",
            "idle_animation": "elastic_hop",
            "leash_length": 2.2,
            "equip_sound": f"{namespace}:pets.fox_chirp",
        },
        {
            "id": "starlight_fairy_companion_balloon",
            "type": "BALLOON_ENTITY_MEG",
            "display_name": "Starlight Fairy Companion",
            "permission": "omnisamp.cosmetic.starlight_fairy_companion_balloon",
            "meg_model": "starlight_fairy_companion_hybrid",
            "idle_animation": "starburst_flutter",
            "leash_length": 2.5,
            "equip_sound": f"{namespace}:pets.fairy_sparkle_cast",
        },
    ]

    items_list = [dict(c) for c in cosmetics] if cosmetics is not None else default_cosmetics
    cosmetics_doc = {
        "cosmetics": {entry["id"]: entry for entry in items_list},
    }

    yaml_docs = {
        "CosmeticsCore/config.yml": config_doc,
        "CosmeticsCore/cosmetics/omnistudio_cosmetics.yml": cosmetics_doc,
    }
    result = _emit_docs(out_dir, yaml_docs)
    result["cosmetic_ids"] = [entry["id"] for entry in items_list]
    result["cosmetic_types"] = sorted({entry["type"] for entry in items_list})
    return result


# ---------------------------------------------------------------------------
# 5. MythicCrucible 5.13.1 Skill-Weapons & Multi-State Furniture Compiler
# ---------------------------------------------------------------------------


def compile_mythiccrucible_pack(
    out_dir: Optional[Path | str] = None,
    weapons: Optional[Sequence[WeaponSpec]] = None,
    scenes: Optional[Sequence[SceneSpec]] = None,
    namespace: str = DEFAULT_NAMESPACE,
) -> Dict[str, Any]:
    """Compile MythicCrucible 5.13.1 config, skill-weapons, and multi-state furniture."""
    weapon_specs = list(weapons) if weapons is not None else list(DEFAULT_GLOSSY_WEAPONS)
    scene_specs = list(scenes) if scenes is not None else list(DEFAULT_SCENES)

    config_doc = {
        "Generation": {
            "Namespace": namespace,
            "GenerateOnStartup": True,
            "MergeModelEngine": True,
            "MergeMythicHUD": True,
            "MergeHappyHUD": False,
            "MergeEmojy": False,
            "Import": {
                "FromLocation": [],
                "FromUrl": [],
            },
        },
        "Configuration": {
            "Furniture": {
                "Culling": {
                    "Enabled": True,
                    "Interval": 10,
                    "ForceAll": False,
                    "MinDistance": 16,
                    "MaxDistance": 64,
                    "PaddingWidth": 1.5,
                    "PaddingHeight": 1.5,
                }
            }
        },
    }

    weapons_doc: Dict[str, Any] = {}
    for w in weapon_specs:
        skills = [
            f"skill{{s={w.swing_skill}}} @target ~onSwing",
            f"skill{{s={w.use_skill}}} @self ~onUse",
            f"skill{{s={w.equip_skill}}} @self ~onEquip",
        ]
        if w.break_skill:
            skills.append(f"skill{{s={w.break_skill}}} @targetlocation ~onBlockBreak")
        else:
            skills.append("sound{s=minecraft:block.amethyst_block.hit;v=0.6;p=1.4} @self ~onBlockBreak")

        weapons_doc[w.item_id] = {
            "Id": w.material,
            "Model": w.custom_model_data,
            "Display": f"<gold>{w.display_name}",
            "Lore": [
                f"<gray>{w.summary}",
                f"<yellow>Left-Click: <white>{w.swing_skill}",
                f"<yellow>Right-Click: <white>{w.use_skill}",
            ],
            "Attributes": {
                "MainHand": {
                    "AttackDamage": w.attack_damage,
                    "AttackSpeed": w.attack_speed,
                }
            },
            "Options": {
                "Unbreakable": True,
                "HideFlags": True,
            },
            "Skills": skills,
        }

    furniture_doc: Dict[str, Any] = {
        "arcanist_spell_table": {
            "Id": "PAPER",
            "Model": 73001,
            "Display": "<light_purple>Arcanist Spell Table",
            "Type": "FURNITURE",
            "Furniture": {
                "Material": "PAPER",
                "DefaultState": "IDLE",
                "States": {
                    "IDLE": {"Model": 73001, "LightLevel": 6},
                    "CHANNELING": {"Model": 73002, "LightLevel": 14},
                },
                "Placement": "FLOOR",
                "Barriers": ["0,0,0", "1,0,0"],
                "Lights": ["0,1,0 12"],
                "Hitbox": {"Width": 1.8, "Height": 1.1},
                "DropSelf": True,
            },
            "FurnitureSkills": [
                "setfurniturestate{state=CHANNELING} @Furniture ~onInteract ?furniturestate{s=IDLE}",
                "setfurniturestate{state=IDLE} @Furniture ~onInteract ?furniturestate{s=CHANNELING}",
                "togglelights @Furniture ~onInteract",
            ],
        },
        "royal_dragon_throne": {
            "Id": "PAPER",
            "Model": 73011,
            "Display": "<gold>Royal Dragon Throne",
            "Type": "FURNITURE",
            "Furniture": {
                "Material": "PAPER",
                "DefaultState": "UNOCCUPIED",
                "States": {
                    "UNOCCUPIED": {"Model": 73011, "LightLevel": 4},
                    "EMPOWERED": {"Model": 73012, "LightLevel": 11},
                },
                "Placement": "FLOOR",
                "Seats": ["0.0,0.65,0.0"],
                "Barriers": ["0,0,0", "0,1,0"],
                "Lights": ["0,2,0 9"],
                "Hitbox": {"Width": 1.4, "Height": 2.4},
                "DropSelf": True,
            },
            "FurnitureSkills": [
                "setfurniturestate{state=EMPOWERED} @Furniture ~onBlockSit",
                "sound{s=minecraft:entity.ender_dragon.growl;v=0.4;p=1.5} @self ~onBlockSit",
            ],
        },
        "celestial_runestone_portal": {
            "Id": "PAPER",
            "Model": 73021,
            "Display": "<aqua>Celestial Runestone Portal",
            "Type": "FURNITURE",
            "Furniture": {
                "Material": "PAPER",
                "DefaultState": "DORMANT",
                "States": {
                    "DORMANT": {"Model": 73021, "LightLevel": 5},
                    "ACTIVE": {"Model": 73022, "LightLevel": 15},
                    "SURGE": {"Model": 73023, "LightLevel": 15},
                },
                "Placement": "FLOOR",
                "Barriers": ["-1,0,0", "1,0,0", "-1,1,0", "1,1,0", "0,2,0"],
                "Lights": ["0,1,0 15"],
                "Hitbox": {"Width": 3.0, "Height": 3.5},
                "DropSelf": True,
            },
            "FurnitureSkills": [
                "setfurniturestate{state=ACTIVE} @Furniture ~onInteract ?furniturestate{s=DORMANT}",
                "setfurniturestate{state=SURGE} @Furniture ~onInteract ?furniturestate{s=ACTIVE}",
                "setfurniturestate{state=DORMANT} @Furniture ~onInteract ?furniturestate{s=SURGE}",
                "togglelights @Furniture ~onInteract",
            ],
        },
    }

    for idx, scene in enumerate(scene_specs):
        base_cmd = 73100 + idx * 10
        furniture_doc[f"{scene.scene_id}_anchor"] = {
            "Id": "PAPER",
            "Model": base_cmd,
            "Display": f"<gold>{scene.display_name} Anchor",
            "Type": "FURNITURE",
            "Furniture": {
                "Material": "PAPER",
                "DefaultState": "STANDBY",
                "States": {
                    "STANDBY": {"Model": base_cmd, "LightLevel": 8},
                    "ACTIVE": {"Model": base_cmd + 1, "LightLevel": 14},
                },
                "Placement": "FLOOR",
                "Seats": ["0.0,0.6,0.0"],
                "Barriers": ["0,0,0"],
                "Lights": ["0,1,0 10"],
                "Hitbox": {"Width": 1.6, "Height": 1.4},
                "DropSelf": True,
            },
            "FurnitureSkills": [
                "setfurniturestate{state=ACTIVE} @Furniture ~onInteract ?furniturestate{s=STANDBY}",
                "setfurniturestate{state=STANDBY} @Furniture ~onInteract ?furniturestate{s=ACTIVE}",
                f'command{{c="hexo-dialogues open {scene.npc_slug} <trigger.name>"}} @self ~onInteract',
            ],
        }

    yaml_docs = {
        "MythicCrucible/config.yml": config_doc,
        "MythicCrucible/items/omnistudio_weapons.yml": weapons_doc,
        "MythicCrucible/items/omnistudio_furniture.yml": furniture_doc,
    }
    result = _emit_docs(out_dir, yaml_docs)
    result["weapons"] = [w.item_id for w in weapon_specs]
    result["furniture"] = list(furniture_doc.keys())
    return result


# ---------------------------------------------------------------------------
# 6. Nexo 1.28 Native Config Compiler
# ---------------------------------------------------------------------------


def compile_nexo_128_pack(
    out_dir: Optional[Path | str] = None,
    catalog_entries: Optional[Sequence[Mapping[str, Any]]] = None,
    namespace: str = DEFAULT_NAMESPACE,
) -> Dict[str, Any]:
    """Compile authentic nexo-1.28.jar mechanics, items, furniture, connectables, crops, glyphs, and sounds."""
    _ = catalog_entries  # Reserved for custom extensions while maintaining full studio coverage.

    mechanics_doc = {
        "commands": {"enabled": True},
        "armor_effects": {"enabled": True},
        "custom": {"enabled": True},
        "itemtype": {"enabled": True},
        "soulbound": {"enabled": True},
        "backpack": {"enabled": True},
        "misc": {"enabled": True},
        "trident": {"enabled": True, "display_transform": "HEAD"},
        "custom_blocks": {
            "noteblock": {"enabled": True},
            "stringblock": {"enabled": True},
            "chorusblock": {"enabled": False},
            "custom_block_sounds": {"enabled": True},
        },
        "furniture": {
            "enabled": True,
            "tool_types": ["AXE", "PICKAXE"],
            "evolution_check_delay": 20,
            "custom_block_sounds": True,
            "default_rotatable_on_sneak": True,
            "default_properties": {
                "display_transform": "FIXED",
                "scale": {"x": 1.0, "y": 1.0, "z": 1.0},
            },
        },
    }

    weapons_doc: Dict[str, Any] = {}
    for w in DEFAULT_GLOSSY_WEAPONS:
        entry: Dict[str, Any] = {
            "itemname": f"<gold>{w.display_name}",
            "material": w.material,
            "color": w.color_hex,
            "Pack": {
                "model": f"{namespace}:item/{w.item_id}",
                "texture": f"{namespace}:item/{w.item_id}",
                "custom_model_data": w.custom_model_data,
            },
            "Components": {
                "item_model": f"{namespace}:{w.item_id}",
            },
            "Mechanics": {
                "soulbound": {"enabled": False},
            },
        }
        if w.material == "TRIDENT":
            entry["Mechanics"]["trident"] = {"display_transform": "HEAD"}
        weapons_doc[w.item_id] = entry

    furniture_scenes_doc: Dict[str, Any] = {
        "arcanist_spell_table": {
            "itemname": "<light_purple>Arcanist Spell Table",
            "material": "PAPER",
            "Pack": {
                "model": f"{namespace}:furniture/arcanist_spell_table",
                "custom_model_data": 73001,
            },
            "Components": {"item_model": f"{namespace}:arcanist_spell_table"},
            "Mechanics": {
                "furniture": {
                    "rotatable": True,
                    "facing": "NORTH",
                    "restricted_rotation": "VERY_STRICT",
                    "limited_placing": {"roof": False, "floor": True, "wall": False},
                    "block_sounds": {
                        "place_sound": "minecraft:block.wood.place",
                        "break_sound": "minecraft:block.wood.break",
                    },
                    "hitbox": {
                        "barriers": ["0,0,0", "1,0,0"],
                        "interactions": ["0,0,0 1.0,1.0", "1,0,0 1.0,1.0"],
                    },
                    "seats": [],
                    "drop": {
                        "silktouch": False,
                        "loots": [{"nexo_item": "arcanist_spell_table", "probability": 1.0}],
                    },
                    "properties": {
                        "display_transform": "FIXED",
                        "scale": {"x": 1.0, "y": 1.0, "z": 1.0},
                    },
                },
                "connectable": {"type": "ITEM_MODEL"},
            },
        },
        "royal_dragon_throne": {
            "itemname": "<gold>Royal Dragon Throne",
            "material": "PAPER",
            "Pack": {
                "model": f"{namespace}:furniture/royal_dragon_throne",
                "custom_model_data": 73011,
            },
            "Components": {"item_model": f"{namespace}:royal_dragon_throne"},
            "Mechanics": {
                "furniture": {
                    "rotatable": True,
                    "facing": "NORTH",
                    "restricted_rotation": "VERY_STRICT",
                    "limited_placing": {"roof": False, "floor": True, "wall": False},
                    "block_sounds": {
                        "place_sound": "minecraft:block.deepslate.place",
                        "break_sound": "minecraft:block.deepslate.break",
                    },
                    "hitbox": {
                        "barriers": ["0,0,0", "0,1,0"],
                        "interactions": ["0,0,0 1.2,2.2"],
                    },
                    "seats": ["0.0,0.65,0.0"],
                    "drop": {
                        "silktouch": False,
                        "loots": [{"nexo_item": "royal_dragon_throne", "probability": 1.0}],
                    },
                    "properties": {
                        "display_transform": "FIXED",
                        "scale": {"x": 1.0, "y": 1.0, "z": 1.0},
                    },
                },
            },
        },
        "celestial_runestone_portal": {
            "itemname": "<aqua>Celestial Runestone Portal",
            "material": "PAPER",
            "Pack": {
                "model": f"{namespace}:furniture/celestial_runestone_portal",
                "custom_model_data": 73021,
            },
            "Components": {"item_model": f"{namespace}:celestial_runestone_portal"},
            "Mechanics": {
                "furniture": {
                    "rotatable": True,
                    "facing": "NORTH",
                    "restricted_rotation": "VERY_STRICT",
                    "limited_placing": {"roof": False, "floor": True, "wall": False},
                    "block_sounds": {
                        "place_sound": "minecraft:block.amethyst_block.place",
                        "break_sound": "minecraft:block.amethyst_block.break",
                    },
                    "hitbox": {
                        "barriers": ["-1,0,0", "1,0,0", "-1,1,0", "1,1,0", "0,2,0"],
                        "interactions": ["0,0,0 2.6,3.2"],
                    },
                    "seats": [],
                    "drop": {
                        "silktouch": False,
                        "loots": [{"nexo_item": "celestial_runestone_portal", "probability": 1.0}],
                    },
                    "properties": {
                        "display_transform": "FIXED",
                        "scale": {"x": 1.0, "y": 1.0, "z": 1.0},
                    },
                },
                "connectable": {"type": "ITEM_MODEL"},
            },
        },
    }

    for idx, scene in enumerate(DEFAULT_SCENES):
        furniture_scenes_doc[f"{scene.scene_id}_prop"] = {
            "itemname": f"<gold>{scene.display_name} Prop",
            "material": "PAPER",
            "Pack": {
                "model": f"{namespace}:scenes/{scene.scene_id}_prop",
                "custom_model_data": 73200 + idx,
            },
            "Components": {"item_model": f"{namespace}:{scene.scene_id}_prop"},
            "Mechanics": {
                "furniture": {
                    "rotatable": True,
                    "facing": "NORTH",
                    "restricted_rotation": "VERY_STRICT",
                    "limited_placing": {"roof": False, "floor": True, "wall": False},
                    "block_sounds": {
                        "place_sound": "minecraft:block.wood.place",
                        "break_sound": "minecraft:block.wood.break",
                    },
                    "hitbox": {
                        "barriers": ["0,0,0"],
                        "interactions": ["0,0,0 1.0,0.6"],
                    },
                    "seats": ["0.0,0.6,0.0"],
                    "drop": {
                        "silktouch": False,
                        "loots": [{"nexo_item": f"{scene.scene_id}_prop", "probability": 1.0}],
                    },
                    "properties": {
                        "display_transform": "FIXED",
                        "scale": {"x": 0.5, "y": 0.5, "z": 0.5},
                    },
                },
                "connectable": {"type": "ITEM_MODEL"},
            },
        }

    crops_doc: Dict[str, Any] = {}
    for crop_idx, (crop_id, crop_name) in enumerate(
        [("starlight_berry_crop", "Starlight Berry"), ("lunar_lotus_crop", "Lunar Lotus")]
    ):
        for stage in range(4):
            stage_key = f"{crop_id}_stage_{stage}"
            crops_doc[stage_key] = {
                "itemname": f"<green>{crop_name} (Stage {stage})",
                "material": "PAPER",
                "Pack": {
                    "model": f"{namespace}:crops/{stage_key}",
                    "texture": f"{namespace}:crops/{stage_key}",
                    "custom_model_data": 74000 + crop_idx * 10 + stage,
                },
                "Components": {"item_model": f"{namespace}:{stage_key}"},
                "Mechanics": {
                    "stringblock": {
                        "custom_variation": crop_idx * 10 + stage + 1,
                        "hardness": 0.2,
                        "drop": {
                            "silktouch": False,
                            "loots": [{"nexo_item": f"{crop_id}_stage_0", "probability": 1.0}],
                        },
                    }
                },
            }

    glyphs_doc: Dict[str, Any] = {
        "omnihud_hp_bg": {
            "texture": f"{namespace}:hud/hp_bar_bg.png",
            "font": "minecraft:default",
            "ascent": 8,
            "height": 17,
        },
        "omnihud_mana_bg": {
            "texture": f"{namespace}:hud/mana_bar_bg.png",
            "font": "minecraft:default",
            "ascent": 8,
            "height": 12,
        },
        "omnihud_level_diamond": {
            "texture": f"{namespace}:hud/level_diamond_64.png",
            "font": "minecraft:default",
            "ascent": 18,
            "height": 32,
        },
        "omnihud_compass_tape": {
            "texture": f"{namespace}:hud/compass_tape_182x16.png",
            "font": "minecraft:default",
            "ascent": 8,
            "height": 16,
        },
        "omnihud_skill_frame": {
            "texture": f"{namespace}:hud/skill_slot_20x20.png",
            "font": "minecraft:default",
            "ascent": 9,
            "height": 20,
        },
        "omnihud_party_bg": {
            "texture": f"{namespace}:hud/party_row_100x20.png",
            "font": "minecraft:default",
            "ascent": 9,
            "height": 20,
        },
        "kfx_selector_bg": {
            "texture": f"{namespace}:gui/kfx_selector_27.png",
            "font": "minecraft:default",
            "ascent": 13,
            "height": 168,
        },
        "scene_editor_bg": {
            "texture": f"{namespace}:gui/scene_editor_36.png",
            "font": "minecraft:default",
            "ascent": 13,
            "height": 186,
        },
    }

    sound_entries: List[Dict[str, Any]] = []
    for kfx in DEFAULT_KILL_EFFECTS:
        sound_entries.append(
            {
                "id": f"{namespace}:{kfx.sound_slug}",
                "sound": f"{namespace}:kfx/{kfx.effect_id}",
                "stream": False,
                "preload": True,
                "volume": 1.0,
                "pitch": 1.0,
                "weight": 1,
                "attenuation_distance": 24,
            }
        )
    sound_entries.append(
        {
            "id": f"{namespace}:music.celestial_podium_theme",
            "sound": f"{namespace}:music/celestial_podium_theme",
            "stream": True,
            "preload": False,
            "volume": 0.85,
            "pitch": 1.0,
            "weight": 1,
            "attenuation_distance": 32,
            "jukebox_playable": {
                "comparator_output": 12,
                "range": 48.0,
                "length_in_seconds": 142,
                "description": "OmniStudio - Celestial Podium Theme",
            },
        }
    )

    sounds_doc = {
        "settings": {"generate_sounds": True},
        "sounds": sound_entries,
    }

    yaml_docs = {
        "Nexo128/mechanics.yml": mechanics_doc,
        "Nexo128/items/omnistudio_weapons.yml": weapons_doc,
        "Nexo128/items/omnistudio_furniture_scenes.yml": furniture_scenes_doc,
        "Nexo128/items/omnistudio_crops.yml": crops_doc,
        "Nexo128/glyphs/omnistudio_hud_glyphs.yml": glyphs_doc,
        "Nexo128/sounds.yml": sounds_doc,
    }
    result = _emit_docs(out_dir, yaml_docs)
    result["weapon_count"] = len(weapons_doc)
    result["furniture_count"] = len(furniture_scenes_doc)
    result["glyph_count"] = len(glyphs_doc)
    return result


# ---------------------------------------------------------------------------
# 7. HexoUI Ecosystem Compiler (HexoDialogues + GameUI + HexoWiki + MythicHUD)
# ---------------------------------------------------------------------------


def _build_scene_dialogue(scene: SceneSpec, namespace: str) -> Dict[str, Any]:
    """Build an authentic HexoDialogues 1.0.0 branching dialogue file for a Scene NPC."""
    trust_counter = f"{scene.npc_slug}_trust"
    met_flag = f"met_{scene.npc_slug}"
    rp_name_flag = "rp_name_configured"

    pages: Dict[str, Any] = {
        "first_meeting": {
            "text": (
                f"Welcome, traveler. I am {scene.npc_title}. "
                "Our frontier depends on steel, resolve, and clear allegiances."
            ),
            "options": [
                {
                    "text": "Introduce myself (Choose Username or Custom RP Name)",
                    "conditions": [{"type": "NO_FLAG", "flag": rp_name_flag}],
                    "actions": [
                        {"type": "SET_FLAG", "flag": met_flag, "expires-after": "30d"},
                        {"type": "ADD_COUNTER", "counter": trust_counter, "amount": 1},
                        {
                            "type": "COMMAND",
                            "run-as": "CONSOLE",
                            "command": "omniclass rpname-dialog %player_name%",
                        },
                        {"type": "PAGE", "page": "rp_name_confirmed"},
                    ],
                },
                {
                    "text": "Side with the Restorationists (Reopen ancient gateways)",
                    "conditions": [{"type": "PERMISSION", "permission": "omnisamp.story.act1"}],
                    "actions": [
                        {"type": "SET_FLAG", "flag": met_flag},
                        {"type": "ADD_COUNTER", "counter": "restorationist_trust", "amount": 2},
                        {"type": "SOUND", "sound": f"{namespace}:ui.dialogue_select"},
                        {"type": "PAGE", "page": "faction_ack_restorationist"},
                    ],
                },
                {
                    "text": "Caution against ancient gateways (Isolationist stance)",
                    "conditions": [{"type": "NO_PERMISSION", "permission": "omnisamp.story.locked"}],
                    "actions": [
                        {"type": "SET_FLAG", "flag": met_flag},
                        {"type": "ADD_COUNTER", "counter": "isolationist_trust", "amount": 2},
                        {"type": "SOUND", "sound": f"{namespace}:ui.dialogue_select"},
                        {"type": "PAGE", "page": "faction_ack_isolationist"},
                    ],
                },
            ],
        },
        "rp_name_confirmed": {
            "text": (
                "Your chosen name is recorded in the Council ledger. "
                "How may I assist your expedition today?"
            ),
            "continue": {
                "label": "Open Services",
                "actions": [
                    {"type": "SET_FLAG", "flag": rp_name_flag},
                    {"type": "PAGE", "page": "veteran_hub"},
                ],
            },
        },
        "faction_ack_restorationist": {
            "text": (
                "Reopening the transit gates carries risk, yet trade keeps these walls standing. "
                "Your Restorationist standing is now %hexodialogues_counter_restorationist_trust%."
            ),
            "continue": {
                "label": "Return to main topics",
                "actions": [{"type": "PAGE", "page": "veteran_hub"}],
            },
        },
        "faction_ack_isolationist": {
            "text": (
                "Wise caution. The collapse taught us what sleeps behind broken seals. "
                "Your Isolationist standing is now %hexodialogues_counter_isolationist_trust%."
            ),
            "continue": {
                "label": "Return to main topics",
                "actions": [{"type": "PAGE", "page": "veteran_hub"}],
            },
        },
        "veteran_hub": {
            "text": (
                f"Good to see you again. Your trust standing here is "
                f"%hexodialogues_counter_{trust_counter}%."
            ),
            "options": [
                {
                    "text": "Offer 1 Diamond to fund frontier supplies (+3 trust)",
                    "conditions": [{"type": "ITEM", "material": "DIAMOND", "amount": 1}],
                    "actions": [
                        {"type": "TAKE_ITEM", "material": "DIAMOND", "amount": 1},
                        {"type": "ADD_COUNTER", "counter": trust_counter, "amount": 3},
                        {"type": "MESSAGE", "message": "<green>Contribution accepted. Trust increased."},
                        {"type": "PAGE", "page": "veteran_hub"},
                    ],
                },
                {
                    "text": "Claim Veteran Council Briefing (Trust >= 3)",
                    "conditions": [
                        {
                            "type": "COUNTER",
                            "counter": trust_counter,
                            "operator": "AT_LEAST",
                            "value": 3,
                        }
                    ],
                    "actions": [
                        {"type": "SET_COUNTER", "counter": "council_briefed", "value": 1},
                        {"type": "MESSAGE", "message": "<gold>Unlocked Act 2 Council dossier."},
                        {"type": "PAGE", "page": "lore_briefing"},
                    ],
                },
                {
                    "text": "Inspect OmniStudio Wiki Entry",
                    "conditions": [
                        {
                            "type": "PLACEHOLDER",
                            "placeholder": "%player_level%",
                            "operator": "AT_LEAST",
                            "value": "1",
                        }
                    ],
                    "actions": [
                        {
                            "type": "COMMAND",
                            "run-as": "PLAYER",
                            "command": f"hexowiki open {scene.scene_id}",
                        }
                    ],
                },
            ],
        },
        "lore_briefing": {
            "text": (
                "Scout reports confirm energy spikes around the Celestial Runestone Portal. "
                "Prepare your party before entering the dungeon gate."
            ),
            "continue": {
                "label": "Understood",
                "actions": [
                    {"type": "REMOVE_FLAG", "flag": "pending_council_alert"},
                    {"type": "DIALOGUE", "dialogue": scene.npc_slug},
                ],
            },
        },
    }

    return {
        "speaker": scene.npc_title,
        "subtitle": scene.npc_subtitle,
        "typing-chars-per-second": 38,
        "closable": True,
        "start": [
            {
                "conditions": [{"type": "FLAG", "flag": met_flag}],
                "page": "veteran_hub",
            },
            {
                "conditions": [],
                "page": "first_meeting",
            },
        ],
        "pages": pages,
    }


def compile_hexoui_suite(
    out_dir: Optional[Path | str] = None,
    catalog_entries: Optional[Sequence[Mapping[str, Any]]] = None,
    namespace: str = DEFAULT_NAMESPACE,
) -> Dict[str, Any]:
    """Compile HexoDialogues 1.0.0, GameUI 0.0.34, HexoWiki 1.0.5, and MythicHUD 1.3.6 / OmniHUD."""
    entries = list(catalog_entries) if catalog_entries is not None else get_default_50_catalog()

    # --- HexoDialogues 1.0.0 ---
    hd_config = {
        "folia-supported": True,
        "typing": {
            "mode": "TYPED",
            "chars-per-second": 38,
        },
        "sounds": {
            "typing": "minecraft:block.note_block.hat",
            "typing-every-chars": 3,
            "volume": 0.35,
            "pitch": 1.6,
            "hover": "minecraft:ui.button.click",
            "click": "minecraft:block.amethyst_block.chime",
            "open": "minecraft:item.book.page_turn",
        },
        "portrait": {
            "yaw-degrees": 20.0,
            "drag-degrees-per-px": 0.8,
            "recent-click-seconds": 1.5,
        },
        "betonquest": {
            "enabled": False,
            "io-name": "hexodialogues",
            "replace-io": False,
        },
        "paper-dialog-integration": {
            "enabled": True,
            "min-version": "1.21.6",
            "rp-name-command": "omniclass rpname-dialog %player_name%",
            "fallback-ui": "CHEST",
        },
    }

    hd_theme = {
        "font": "ibmplex",
        "window": {
            "image": f"{namespace}:dialogues/parchment_window_800x600.png",
            "size": {"width": 800, "height": 600},
        },
        "badge": {
            "image": f"{namespace}:dialogues/speaker_badge.png",
            "box": [296, 124, 440, 44],
        },
        "close-button": {
            "image": f"{namespace}:dialogues/btn_close.png",
            "hover-image": f"{namespace}:dialogues/btn_close_hover.png",
            "box": [736, 48, 28, 28],
        },
        "portrait-box": {
            "frame": [64, 136, 224, 340],
            "face": [74, 146, 204, 316],
        },
        "name": {
            "x": 312,
            "y": 134,
            "max-width-px": 410,
            "text-scale": 1.25,
        },
        "palette": {
            "speaker-name": "#F4D2B1",
            "subtitle-and-hint": "#E4B592",
            "body-text": "#77452F",
            "answer-text": "#A86D40",
            "answer-hover-bg": "#FDEAD8",
            "continue-hover": "#FDE984",
        },
    }

    hd_npcs: Dict[str, Any] = {}
    dialogue_docs: Dict[str, Any] = {}
    for scene in DEFAULT_SCENES:
        hd_npcs[scene.npc_slug] = {
            "subtitle": scene.npc_subtitle,
            "portrait": {
                "model": scene.scene_id,
                "idle-animation": scene.idle_stance_anim,
                "appear-animation": scene.appear_anim,
                "width": 204,
                "height": 316,
                "scale": 1.05,
            },
            "dialogue": scene.npc_slug,
        }
        dialogue_docs[f"HexoDialogues/dialogues/{scene.npc_slug}.yml"] = _build_scene_dialogue(
            scene, namespace
        )

    # --- GameUI 0.0.34 ---
    gameui_inventory_modes = {
        "schema-package": "dev.hexacore.hexoui",
        "preset-id": "omnistudio_inventory_modes",
        "params": {
            "panel_width": 360,
            "panel_height": 220,
            "accent_color": "#D97706",
            "bg_color": "#1E1B18",
        },
        "elements": [
            {
                "id": "backdrop_rect",
                "type": "RECT",
                "anchor": {"x": 0.5, "y": 0.5},
                "x": "{{ -panel_width / 2 }}",
                "y": "{{ -panel_height / 2 }}",
                "size": {"width": 360, "height": 220},
                "color": "#1E1B18",
                "corner": {"shape": "CUT", "size": 8},
                "visible": "{= true }",
            },
            {
                "id": "header_title",
                "type": "TEXT",
                "anchor": {"x": 0.5, "y": 0.5},
                "x": "{{ -150 }}",
                "y": "{{ -92 }}",
                "size": {"width": 300, "height": 24},
                "color": "#F4D2B1",
                "text": "OmniSMP Interface Mode",
                "visible": "{= true }",
            },
            {
                "id": "preview_emblem",
                "type": "IMAGE",
                "anchor": {"x": 0.5, "y": 0.5},
                "x": "{{ -150 }}",
                "y": "{{ -56 }}",
                "size": {"width": 64, "height": 64},
                "image": f"{namespace}:ui/mode_emblem.png",
                "visible": "{= true }",
            },
            {
                "id": "mode_chest_btn",
                "type": "ITEM",
                "select": "ui_mode == 'CHEST'",
                "anchor": {"x": 0.5, "y": 0.5},
                "x": "{{ -64 }}",
                "y": "{{ -48 }}",
                "size": {"width": 110, "height": 44},
                "item": "minecraft:chest",
                "color": "#2A2420",
                "corner": {"shape": "CUT", "size": 6},
                "hover": {"color": "#3B312B", "opacity": 0.95},
                "visible": "{= true }",
            },
            {
                "id": "mode_dialog_btn",
                "type": "MODEL",
                "select": "ui_mode == 'DIALOG'",
                "anchor": {"x": 0.5, "y": 0.5},
                "x": "{{ 58 }}",
                "y": "{{ -48 }}",
                "size": {"width": 110, "height": 44},
                "model": f"{namespace}:arcanist_spell_table",
                "color": "#2A2420",
                "corner": {"shape": "CUT", "size": 6},
                "hover": {"color": "#4A3A28", "opacity": 0.95},
                "visible": "{= protocol_version >= 771 }",
            },
        ],
    }

    gameui_paper_modals = {
        "api-target": "paper-1.21.6-dialog",
        "fallback-mode": "CHEST",
        "modals": {
            "rp_name_choice": {
                "title": "Choose Your Character Name",
                "external-title": "OmniSMP Identity",
                "can-close-with-escape": False,
                "inputs": [
                    {
                        "key": "rp_name",
                        "type": "TEXT",
                        "label": "Custom Roleplay Name (3-20 ASCII letters)",
                        "max-length": 20,
                        "initial": "%player_name%",
                    }
                ],
                "actions": [
                    {
                        "id": "use_username",
                        "label": "Use Minecraft Username",
                        "payload": "omniclass:rpname_default",
                    },
                    {
                        "id": "confirm_rp_name",
                        "label": "Confirm Custom Name",
                        "payload": "omniclass:rpname_custom",
                    },
                ],
            },
            "class_confirm_modal": {
                "title": "Confirm Class Selection",
                "can-close-with-escape": True,
                "inputs": [
                    {
                        "key": "profile_slot",
                        "type": "SINGLE_OPTION",
                        "label": "Character Profile Slot",
                        "options": ["Slot 1", "Slot 2", "Slot 3"],
                    },
                    {
                        "key": "hardcore_mode",
                        "type": "BOOLEAN",
                        "label": "Enable Ironman Modifier",
                        "initial": False,
                    },
                ],
                "actions": [
                    {
                        "id": "confirm_class",
                        "label": "Enter World",
                        "payload": "omniclass:confirm_outro",
                    },
                    {
                        "id": "cancel_class",
                        "label": "Return to Podium",
                        "payload": "omniclass:return_stage",
                    },
                ],
            },
        },
    }

    # --- HexoWiki 1.0.5 ---
    hexowiki_config = {
        "folia-supported": True,
        "default-mode": "display",
        "modes": {
            "display": {
                "enabled": True,
                "draggable-3d-preview": True,
                "auto-spin-deg-per-tick": 1.2,
            },
            "dialog": {
                "enabled": True,
                "iris-shader-safe": True,
                "dialogItemIcons": 24,
            },
        },
    }

    wiki_entries: List[Dict[str, Any]] = []
    for sort_idx, item in enumerate(entries, start=1):
        aid = str(item["asset_id"])
        title = str(item["title"])
        family = str(item["family"])
        action = str(item.get("action_label", "idle"))
        summary = str(item.get("summary", f"OmniStudio catalog entry for {title}."))
        preview_type = str(item.get("preview_type", "ITEM")).upper()

        if preview_type == "MOB":
            preview_block: Dict[str, Any] = {
                "type": "MOB",
                "provider": "AUTO",
                "modelId": aid,
                "mythicMobId": f"Omni_{_to_pascal(aid)}",
                "scale": 1.0,
                "yaw": 32.0,
                "idleAnimation": "idle",
            }
        else:
            preview_block = {
                "type": "ITEM",
                "itemId": f"{namespace}:{aid}",
                "spin": True,
            }

        wiki_entries.append(
            {
                "id": aid,
                "title": title,
                "caption": f"Family: {family}",
                "sortOrder": sort_idx,
                "published": True,
                "preview": preview_block,
                "sections": [
                    {
                        "kind": "TEXT",
                        "heading": "Overview",
                        "body": summary,
                    },
                    {
                        "kind": "STATS",
                        "rows": [
                            {"icon": "TAG", "label": "Catalog ID", "value": aid},
                            {"icon": "STAR", "label": "Family", "value": family},
                            {"icon": "BOLT", "label": "Signature Action", "value": action},
                        ],
                    },
                    {
                        "kind": "CRAFTING",
                        "itemId": f"{namespace}:{aid}",
                    },
                    {
                        "kind": "SKILLS",
                        "skills": [
                            {
                                "icon": "BLADE",
                                "name": _to_pascal(action),
                                "animation": action,
                                "description": f"Executes {action} sequence with particle and audio sync.",
                            }
                        ],
                    },
                    {
                        "kind": "DROPS",
                        "drops": [
                            {
                                "icon": "CHEST",
                                "label": title,
                                "chance": "100%",
                            }
                        ],
                    },
                ],
            }
        )

    hexowiki_catalog_doc = {
        "catalog-version": "6.9.4",
        "entry-count": len(wiki_entries),
        "entries": wiki_entries,
    }

    # --- MythicHUD 1.3.6 / OmniHUD ---
    mythichud_layout = {
        "id": "omnihud_mmorpg",
        "zones": {
            "top_left_party": {
                "row-stride-px": 21,
                "hide-when-solo": True,
                "elements": [
                    {
                        "id": f"party_member_{slot_i}",
                        "type": "asset",
                        "asset": f"omnihud_party_slot_{slot_i}",
                        "align": "left",
                        "position": {"x": 0.0, "y": 100.0},
                        "offset": {"x": 2, "y": -2 - (slot_i - 1) * 21},
                    }
                    for slot_i in range(1, 5)
                ],
            },
            "top_center_compass": {
                "compass-type": "circle",
                "length": 20,
                "space": 2,
                "scale-equation": "1 - t/20",
                "apply-opacity": True,
                "elements": [
                    {
                        "id": "circular_compass",
                        "type": "asset",
                        "asset": "omnihud_compass_tape",
                        "align": "center",
                        "position": {"x": 50.0, "y": 0.0},
                        "offset": {"x": 0, "y": 23},
                    }
                ],
            },
            "top_right_world_quest": {
                "auto-hide-on-cutscene": True,
                "elements": [
                    {
                        "id": "world_info_pill",
                        "type": "asset",
                        "asset": "omnihud_world_info",
                        "align": "right",
                        "position": {"x": 100.0, "y": 0.0},
                        "offset": {"x": -125, "y": 30},
                    }
                ],
            },
            "bottom_center_vitals": {
                "bar-style": "45-deg-bevel",
                "level-crest-size": "64x64",
                "level-crest-split-steps": 25,
                "elements": [
                    {
                        "id": "health_bar",
                        "type": "asset",
                        "asset": "omnihud_hp_bevel_45",
                        "align": "left",
                        "position": {"x": 50.0, "y": 0.0},
                        "offset": {"x": -99, "y": 51},
                    },
                    {
                        "id": "mana_bar",
                        "type": "asset",
                        "asset": "omnihud_mana_bevel_45",
                        "align": "left",
                        "position": {"x": 50.0, "y": 0.0},
                        "offset": {"x": -99, "y": 39},
                    },
                    {
                        "id": "stamina_bar",
                        "type": "asset",
                        "asset": "omnihud_stamina_bevel_45",
                        "align": "left",
                        "position": {"x": 50.0, "y": 0.0},
                        "offset": {"x": 1, "y": 50},
                    },
                    {
                        "id": "food_bar",
                        "type": "asset",
                        "asset": "omnihud_food_bevel_45",
                        "align": "left",
                        "position": {"x": 50.0, "y": 0.0},
                        "offset": {"x": 1, "y": 40},
                    },
                    {
                        "id": "level_diamond_crest",
                        "type": "asset",
                        "asset": "omnihud_level_diamond_64x64",
                        "align": "center",
                        "position": {"x": 50.0, "y": 0.0},
                        "offset": {"x": -1, "y": 27},
                    },
                ],
            },
            "bottom_right_skills": {
                "slot-count": 5,
                "slot-size": "20x20",
                "icon-size": "16x16",
                "elements": [
                    {
                        "id": f"skill_slot_{slot_idx}",
                        "type": "asset",
                        "asset": f"omnihud_skill_slot_{slot_idx}",
                        "align": "right",
                        "position": {"x": 100.0, "y": 0.0},
                        "offset": {"x": -12 - (5 - slot_idx) * 22, "y": 14},
                    }
                    for slot_idx in range(1, 6)
                ],
            },
        },
    }

    mythichud_listeners = {
        "player_health": {
            "value": "%player_health%",
            "max": "%player_max_health%",
        },
        "player_mana": {
            "value": "%mmocore_mana%",
            "max": "%mmocore_stat_max_mana%",
        },
        "player_stamina": {
            "value": "%mmocore_stamina%",
            "max": "%mmocore_stat_max_stamina%",
        },
        "player_food": {
            "value": "%player_food_level%",
            "max": "20",
        },
        "player_level_xp": {
            "value": "%player_exp%",
            "max": "%player_exp_to_level%",
        },
        "target_entity_hp": {
            "value": "%omnihud_target_hp%",
            "max": "%omnihud_target_max_hp%",
        },
    }
    for slot_i in range(1, 5):
        mythichud_listeners[f"party_member_{slot_i}_hp"] = {
            "value": f"%omnihud_party_{slot_i}_hp%",
            "max": f"%omnihud_party_{slot_i}_max_hp%",
        }
    for slot_i in range(1, 6):
        mythichud_listeners[f"skill_slot_{slot_i}_cooldown"] = {
            "value": f"%omnihud_skill_{slot_i}_cd%",
            "max": f"%omnihud_skill_{slot_i}_max_cd%",
        }

    mythichud_popups = {
        "target_entity_hp_popup": {
            "require-unique": True,
            "trigger": "entity_attack",
            "duration-ticks": 20,
            "elements": {
                "bar_bg": {
                    "asset": "omnihud_target_hp_bg_182x8",
                    "align": "center",
                    "position": {"x": 50.0, "y": 0.0},
                    "offset": {"x": 0, "y": 55},
                },
                "bar_fill": {
                    "asset": "omnihud_target_hp_fill_182x8",
                    "align": "center",
                    "position": {"x": 50.0, "y": 0.0},
                    "offset": {"x": 0, "y": 55},
                },
            },
        }
    }

    omnihud_profiles = {
        "version-compatibility": {
            "shader-safe-1-21-8-plus": True,
            "use-core-shader-xp-hide": False,
            "strip-betterhud-core-shaders": True,
            "vanilla-sprite-transparent-override": True,
            "negative-space-font": {
                "bitmap-height-px": 8,
                "space-advance-px": 2,
                "zero-width-char": "\\u200c",
                "compact-menu-shift": -8,
                "panel-menu-shift": -12,
            },
        },
        "gui-scale-profiles": {
            "scale_2": {
                "target-resolution": "1920x1080",
                "party-stride-px": 21,
                "compass-y-offset": 23,
            },
            "scale_3": {
                "target-resolution": "1980x1020",
                "party-stride-px": 21,
                "compass-y-offset": 18,
            },
        },
        "cutscene-auto-hide": {
            "enabled": True,
            "hide-command": "omnihud hide %player_name% cutscene",
            "restore-command": "omnihud restore %player_name% cutscene",
            "integrations": [
                "OmniClassSelect",
                "HexoDialogues",
                "MotionMaker",
            ],
        },
    }

    yaml_docs: Dict[str, Any] = {
        "HexoDialogues/config.yml": hd_config,
        "HexoDialogues/theme.yml": hd_theme,
        "HexoDialogues/npcs.yml": hd_npcs,
        "GameUI/dialog/presets/inventory_modes.yml": gameui_inventory_modes,
        "GameUI/dialog/modals/paper_1216_dialogs.yml": gameui_paper_modals,
        "HexoWiki/config.yml": hexowiki_config,
        "HexoWiki/entries/omnistudio_50_catalog.yml": hexowiki_catalog_doc,
        "MythicHUD/layouts/omnihud_mmorpg.yml": mythichud_layout,
        "MythicHUD/listeners/omnihud_listeners.yml": mythichud_listeners,
        "MythicHUD/popups/omnihud_popups.yml": mythichud_popups,
        "MythicHUD/omnihud_profiles.yml": omnihud_profiles,
    }
    yaml_docs.update(dialogue_docs)

    result = _emit_docs(out_dir, yaml_docs)
    result["dialogue_npcs"] = list(hd_npcs.keys())
    result["wiki_entry_count"] = len(wiki_entries)
    return result


# ---------------------------------------------------------------------------
# 8. ModelEngine R4.2.0 Advanced Blueprint Validator
# ---------------------------------------------------------------------------


def _classify_bone_behavior(bone_name: str) -> List[str]:
    """Classify a bone name against all 12 ModelEngine R4.2.0 BoneBehaviorTypes."""
    low = bone_name.strip().lower()
    matched: List[str] = []

    if low.startswith("hi_") or low.startswith("ir_") or low.startswith("il_") or low.startswith("ih_"):
        matched.append("ITEM")
    elif low.startswith("h_"):
        matched.append("HEAD")

    if low.startswith("g_"):
        matched.append("GHOST")

    if low.startswith(("phead_", "pbody_", "pleft_arm_", "pright_arm_", "pleft_leg_", "pright_leg_")):
        matched.append("PLAYER_LIMB")
    elif low.startswith("p_") or low.startswith("seat") or low.startswith("mount"):
        matched.append("MOUNT")

    if low.startswith("b_"):
        matched.append("SUB_HITBOX")

    if low.startswith("tag_"):
        matched.append("NAMETAG")

    if low.startswith("seg_"):
        matched.append("SEGMENT")

    if low == "tail" or low.startswith("tail_"):
        matched.append("TAIL")

    if low.startswith("l_"):
        matched.append("LEASH")

    if low.startswith("ob_") or low.startswith("ul_"):
        matched.append("USER_LIMB")

    if low.startswith("ik_") or low.startswith("ef_"):
        matched.append("IK")

    return matched


def _collect_bones_from_bbmodel(bbmodel_dict: Mapping[str, Any]) -> Tuple[List[Dict[str, Any]], int]:
    """Extract all bones/groups from Blockbench 4.x nested outliner or 5.0 groups-by-UUID format."""
    groups_by_uuid: Dict[str, Mapping[str, Any]] = {}
    for grp in bbmodel_dict.get("groups") or []:
        if isinstance(grp, Mapping) and grp.get("uuid"):
            groups_by_uuid[str(grp["uuid"])] = grp

    bones: List[Dict[str, Any]] = []
    max_depth = 0

    def _walk(nodes: Iterable[Any], depth: int, parent_name: Optional[str]) -> None:
        nonlocal max_depth
        for node in nodes:
            if isinstance(node, str):
                grp = groups_by_uuid.get(node)
                if grp is not None:
                    bname = str(grp.get("name", "")).strip()
                    max_depth = max(max_depth, depth)
                    bones.append(
                        {
                            "name": bname,
                            "origin": grp.get("origin", [0, 0, 0]),
                            "depth": depth,
                            "parent": parent_name,
                        }
                    )
                continue
            if not isinstance(node, Mapping):
                continue

            node_uuid = str(node.get("uuid", ""))
            resolved = groups_by_uuid.get(node_uuid, node)
            bname = str(resolved.get("name", node.get("name", ""))).strip()
            origin = resolved.get("origin", node.get("origin", [0, 0, 0]))
            if bname:
                max_depth = max(max_depth, depth)
                bones.append(
                    {
                        "name": bname,
                        "origin": origin,
                        "depth": depth,
                        "parent": parent_name,
                    }
                )
            children = node.get("children")
            if isinstance(children, list):
                _walk(children, depth + 1, bname or parent_name)

    outliner = bbmodel_dict.get("outliner")
    if isinstance(outliner, list):
        _walk(outliner, 1, None)

    # Also capture standalone Blockbench 5.0 groups not already visited in outliner.
    seen_names = {b["name"] for b in bones}
    for grp in groups_by_uuid.values():
        gname = str(grp.get("name", "")).strip()
        if gname and gname not in seen_names:
            bones.append(
                {
                    "name": gname,
                    "origin": grp.get("origin", [0, 0, 0]),
                    "depth": 1,
                    "parent": None,
                }
            )
            max_depth = max(max_depth, 1)

    return bones, max_depth


def _parse_kf_vec(data_points: Any) -> Optional[Tuple[float, float, float]]:
    """Parse the first Blockbench keyframe data_point into a numeric 3-tuple if possible."""
    if not isinstance(data_points, list) or not data_points:
        return None
    dp = data_points[0]
    if not isinstance(dp, Mapping):
        return None
    try:
        x = float(dp.get("x", 0.0))
        y = float(dp.get("y", 0.0))
        z = float(dp.get("z", 0.0))
        return (x, y, z)
    except (TypeError, ValueError):
        return None


def _clip_has_scale_to_zero_exit(anim: Mapping[str, Any]) -> bool:
    """Verify whether a Kill Effect animation scales down cleanly to [0, 0, 0] near clip end."""
    length = float(anim.get("length", 0.0) or 0.0)
    animators = anim.get("animators") or {}
    if not isinstance(animators, Mapping):
        return False

    for animator in animators.values():
        if not isinstance(animator, Mapping):
            continue
        kfs = animator.get("keyframes") or []
        scale_kfs = [kf for kf in kfs if isinstance(kf, Mapping) and str(kf.get("channel", "")).lower() == "scale"]
        if not scale_kfs:
            continue
        scale_kfs.sort(key=lambda kf: float(kf.get("time", 0.0) or 0.0))
        last_kf = scale_kfs[-1]
        last_time = float(last_kf.get("time", 0.0) or 0.0)
        vec = _parse_kf_vec(last_kf.get("data_points"))
        if vec is None:
            continue
        near_end = (length <= 0.0) or (last_time >= length * 0.65)
        is_zero = abs(vec[0]) <= 0.01 and abs(vec[1]) <= 0.01 and abs(vec[2]) <= 0.01
        if near_end and is_zero:
            return True
    return False


def validate_meg42_blueprint(
    bbmodel_dict: Mapping[str, Any],
    expected_role: str = "generic",
) -> Dict[str, Any]:
    """Validate a .bbmodel dict against ModelEngine R4.2.0 BoneBehaviorTypes and role invariants.

    Supported expected_role values:
      - 'generic'
      - 'killeffect' (aliases: 'kill_effect', 'kfx')
      - 'scene' (alias: 'multi_actor_scene')
      - 'boss'
      - 'cosmetic'
      - 'pet_mount'
    """
    role_raw = (expected_role or "generic").strip().lower()
    role_map = {
        "kill_effect": "killeffect",
        "kfx": "killeffect",
        "multi_actor_scene": "multi_actor_scene",
        "scene": "scene",
        "boss": "boss",
        "cosmetic": "cosmetic",
        "pet_mount": "pet_mount",
        "generic": "generic",
    }
    role = role_map.get(role_raw, role_raw)

    errors: List[str] = []
    warnings: List[str] = []

    if not isinstance(bbmodel_dict, Mapping):
        return {
            "ok": False,
            "expected_role": role,
            "errors": ["bbmodel_dict must be a mapping"],
            "warnings": [],
            "bone_count": 0,
            "element_count": 0,
            "max_hierarchy_depth": 0,
            "detected_behaviors": {k: [] for k in MEG42_BONE_BEHAVIOR_TYPES},
            "behavior_types_supported": list(MEG42_BONE_BEHAVIOR_TYPES),
            "animations": [],
            "role_checks": {},
        }

    bones, max_depth = _collect_bones_from_bbmodel(bbmodel_dict)
    elements = bbmodel_dict.get("elements") or []
    animations = bbmodel_dict.get("animations") or []
    textures = bbmodel_dict.get("textures") or []

    if not bones:
        errors.append("Outliner/groups contains zero bones; ModelEngine requires named bone groups.")

    detected_behaviors: Dict[str, List[str]] = {bt: [] for bt in MEG42_BONE_BEHAVIOR_TYPES}
    bone_names: List[str] = []
    seen_lower: set[str] = set()

    for bone in bones:
        bname = bone["name"]
        bone_names.append(bname)
        low = bname.lower()
        if low in seen_lower:
            errors.append(f"Duplicate bone name detected: '{bname}'.")
        seen_lower.add(low)

        origin = bone.get("origin")
        if isinstance(origin, (list, tuple)) and len(origin) == 3:
            if not all(isinstance(v, (int, float)) and math.isfinite(float(v)) for v in origin):
                errors.append(f"Bone '{bname}' has non-finite origin coordinates.")
        else:
            errors.append(f"Bone '{bname}' has invalid origin vector: {origin!r}.")

        for bt in _classify_bone_behavior(bname):
            detected_behaviors[bt].append(bname)

    anim_by_name: Dict[str, Mapping[str, Any]] = {}
    anim_names: List[str] = []
    for anim in animations:
        if isinstance(anim, Mapping) and anim.get("name"):
            aname = str(anim["name"]).strip()
            anim_names.append(aname)
            anim_by_name[aname.lower()] = anim

    role_checks: Dict[str, Any] = {}

    if role == "killeffect":
        has_body_grey = "body_grey" in seen_lower
        phead_bones = [b for b in bone_names if b.lower().startswith("phead_")]
        has_phead = len(phead_bones) > 0
        has_hitbox = ("hitbox" in seen_lower) or bool(detected_behaviors["SUB_HITBOX"])
        vfx_roots = [
            b["name"]
            for b in bones
            if b["depth"] == 1 and b["name"].lower() not in {"body_grey", "hitbox"}
        ]
        has_dual_rig = has_body_grey and len(vfx_roots) > 0

        spawn_anim = anim_by_name.get("spawn")
        has_spawn_clip = spawn_anim is not None
        spawn_once = bool(spawn_anim and str(spawn_anim.get("loop", "")).lower() == "once")
        spawn_len = float(spawn_anim.get("length", 0.0) or 0.0) if spawn_anim else 0.0
        scale_zero_exit = _clip_has_scale_to_zero_exit(spawn_anim) if spawn_anim else False

        emissive_textures = [
            str(t.get("name", ""))
            for t in textures
            if isinstance(t, Mapping) and str(t.get("name", "")).lower().endswith(("_e", "_e.png"))
        ]

        if not has_body_grey:
            errors.append("KillEffect missing victim dummy root bone 'body_grey'.")
        if not has_phead:
            errors.append("KillEffect missing 'phead_*' player-head bone for victim skin inheritance.")
        if not has_dual_rig:
            errors.append("KillEffect missing secondary VFX overlay root bone alongside 'body_grey'.")
        if not has_hitbox:
            warnings.append("KillEffect has no 'hitbox' or 'b_*' sub-hitbox bone.")
        if not has_spawn_clip:
            errors.append("KillEffect missing required 'spawn' animation clip.")
        else:
            if not spawn_once:
                errors.append("KillEffect 'spawn' animation must set loop='once'.")
            if not scale_zero_exit:
                errors.append("KillEffect 'spawn' animation missing scale-to-[0,0,0] exit keyframe.")
            if not (2.0 <= spawn_len <= 4.0):
                warnings.append(f"KillEffect 'spawn' clip length {spawn_len:.2f}s outside 2.5-3.5s target.")
        if not emissive_textures:
            warnings.append("KillEffect has no '_e' emissive mask texture.")

        role_checks = {
            "has_body_grey": has_body_grey,
            "phead_bones": phead_bones,
            "vfx_overlay_roots": vfx_roots,
            "has_dual_rig": has_dual_rig,
            "has_spawn_clip": has_spawn_clip,
            "spawn_loop_once": spawn_once,
            "spawn_length_sec": spawn_len,
            "scale_to_zero_exit": scale_zero_exit,
            "emissive_textures": emissive_textures,
        }

    elif role in {"scene", "multi_actor_scene"}:
        has_player = "player" in seen_lower
        has_player2 = "player2" in seen_lower
        present_slots = [slot for slot in CANONICAL_CHANGEPART_SLOTS if slot in seen_lower]
        missing_slots = [slot for slot in CANONICAL_CHANGEPART_SLOTS if slot not in seen_lower]
        has_hitbox = ("hitbox" in seen_lower) or bool(detected_behaviors["SUB_HITBOX"])

        if not has_player:
            errors.append("Scene blueprint missing primary actor root bone 'player'.")
        if role == "multi_actor_scene" and not has_player2:
            errors.append("Multi-actor Scene blueprint missing synchronized second actor bone 'player2'.")
        if missing_slots:
            errors.append(
                f"Scene blueprint missing canonical changepart cosmetic slots: {', '.join(missing_slots)}."
            )
        if not has_hitbox:
            warnings.append("Scene blueprint missing 'hitbox' or 'b_*' sub-hitbox bone.")
        if not anim_names:
            warnings.append("Scene blueprint contains no animations.")

        role_checks = {
            "has_player": has_player,
            "has_player2": has_player2,
            "is_multi_actor": has_player and has_player2,
            "present_cosmetic_slots": present_slots,
            "missing_cosmetic_slots": missing_slots,
            "mount_bones": detected_behaviors["MOUNT"],
            "sub_hitbox_bones": detected_behaviors["SUB_HITBOX"],
            "segment_bones": detected_behaviors["SEGMENT"],
        }

    elif role == "boss":
        has_hitbox = ("hitbox" in seen_lower) or bool(detected_behaviors["SUB_HITBOX"])
        has_head = bool(detected_behaviors["HEAD"]) or ("head" in seen_lower)
        has_idle = any("idle" in a.lower() for a in anim_names)
        has_walk = any("walk" in a.lower() for a in anim_names)

        if not has_hitbox:
            errors.append("Boss blueprint missing 'hitbox' or 'b_*' sub-hitbox bone.")
        if not has_head:
            warnings.append("Boss blueprint has no 'h_*' head-tracking bone.")
        if not has_idle:
            errors.append("Boss blueprint missing required 'idle' animation clip.")
        if not has_walk:
            warnings.append("Boss blueprint has no 'walk' locomotion animation clip.")

        role_checks = {
            "has_hitbox": has_hitbox,
            "has_head_behavior": has_head,
            "has_idle_clip": has_idle,
            "has_walk_clip": has_walk,
        }

    return {
        "ok": len(errors) == 0,
        "expected_role": role,
        "errors": errors,
        "warnings": warnings,
        "bone_count": len(bones),
        "element_count": len(elements) if isinstance(elements, list) else 0,
        "max_hierarchy_depth": max_depth,
        "detected_behaviors": detected_behaviors,
        "behavior_types_supported": list(MEG42_BONE_BEHAVIOR_TYPES),
        "animations": anim_names,
        "role_checks": role_checks,
    }


# ---------------------------------------------------------------------------
# 9. Master Entrypoint: Full Ecosystem Bundle Compiler
# ---------------------------------------------------------------------------


def compile_full_ecosystem_bundle(
    out_dir: Path | str,
    catalog_entries: Optional[Sequence[Mapping[str, Any]]] = None,
    namespace: str = DEFAULT_NAMESPACE,
) -> Dict[str, Any]:
    """Emit, validate, and manifest the complete multi-plugin OmniStudio ecosystem bundle."""
    root = Path(out_dir)
    root.mkdir(parents=True, exist_ok=True)
    entries = list(catalog_entries) if catalog_entries is not None else get_default_50_catalog()

    kfx_res = compile_killeffects_suite(out_dir=root, namespace=namespace)
    scenes_res = compile_scenes_and_cosmetics_suite(out_dir=root, namespace=namespace)
    motion_res = compile_motionmaker_structures(out_dir=root, namespace=namespace)
    cosmetics_res = compile_cosmeticscore_pack(out_dir=root, namespace=namespace)
    crucible_res = compile_mythiccrucible_pack(out_dir=root, namespace=namespace)
    nexo_res = compile_nexo_128_pack(out_dir=root, catalog_entries=entries, namespace=namespace)
    hexoui_res = compile_hexoui_suite(out_dir=root, catalog_entries=entries, namespace=namespace)

    all_files: List[Dict[str, Any]] = []
    for res in (kfx_res, scenes_res, motion_res, cosmetics_res, crucible_res, nexo_res, hexoui_res):
        all_files.extend(res["files"])

    validation_errors: List[str] = []
    yaml_validated = 0
    json_validated = 0
    total_lines = 0

    for finfo in all_files:
        fpath = Path(finfo["abs_path"])
        raw = fpath.read_text(encoding="utf-8")
        # The example entries carry the engines' own names; the pack's namespace takes their place.
        renamed = raw.replace("omnistudio", namespace).replace("omnisamp", namespace)
        if renamed != raw:
            raw = renamed
            fpath.write_text(raw, encoding="utf-8", newline="\n")
            finfo["bytes"] = len(raw.encode("utf-8"))
        total_lines += int(finfo["lines"])

        if not raw.isascii():
            validation_errors.append(f"Non-ASCII character detected in {finfo['rel_path']}")

        if finfo["format"] == "yaml":
            try:
                loaded = yaml.safe_load(raw)
                if loaded is None:
                    validation_errors.append(f"Empty YAML in {finfo['rel_path']}")
                else:
                    yaml_validated += 1
            except yaml.YAMLError as exc:
                validation_errors.append(f"YAML parse error in {finfo['rel_path']}: {exc}")
        elif finfo["format"] == "json":
            try:
                json.loads(raw)
                json_validated += 1
            except json.JSONDecodeError as exc:
                validation_errors.append(f"JSON parse error in {finfo['rel_path']}: {exc}")

    manifest = {
        "ok": len(validation_errors) == 0,
        "out_dir": str(root),
        "namespace": namespace,
        "catalog_asset_count": len(entries),
        "total_files": len(all_files),
        "yaml_files_validated": yaml_validated,
        "json_files_validated": json_validated,
        "total_lines": total_lines,
        "suites": {
            "KillEffects": {"effects": kfx_res["effects"], "file_count": len(kfx_res["files"])},
            "Scenes": {"scenes": scenes_res["scenes"], "file_count": len(scenes_res["files"])},
            "MotionMaker": {
                "machines": motion_res["machines"],
                "engines": motion_res["engines"],
                "file_count": len(motion_res["files"]),
            },
            "CosmeticsCore": {
                "cosmetics": cosmetics_res["cosmetic_ids"],
                "types": cosmetics_res["cosmetic_types"],
                "file_count": len(cosmetics_res["files"]),
            },
            "MythicCrucible": {
                "weapons": crucible_res["weapons"],
                "furniture": crucible_res["furniture"],
                "file_count": len(crucible_res["files"]),
            },
            "Nexo128": {
                "weapons": nexo_res["weapon_count"],
                "furniture": nexo_res["furniture_count"],
                "glyphs": nexo_res["glyph_count"],
                "file_count": len(nexo_res["files"]),
            },
            "HexoUI": {
                "dialogue_npcs": hexoui_res["dialogue_npcs"],
                "wiki_entries": hexoui_res["wiki_entry_count"],
                "file_count": len(hexoui_res["files"]),
            },
        },
        "files": all_files,
        "validation_errors": validation_errors,
    }
    return manifest


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="omni_plugin_ecosystem",
        description="Compile and validate OmniStudio multi-plugin RPG ecosystem configs.",
    )
    parser.add_argument(
        "--out",
        required=True,
        help="Target output directory for compiled plugin config suites.",
    )
    parser.add_argument(
        "--namespace",
        default=DEFAULT_NAMESPACE,
        help="Asset namespace prefix (default: omnistudio).",
    )
    args = parser.parse_args(argv)
    manifest = compile_full_ecosystem_bundle(args.out, namespace=args.namespace)
    print(json.dumps(manifest, indent=2))
    return 0 if manifest["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
