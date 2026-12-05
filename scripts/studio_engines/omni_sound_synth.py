#!/usr/bin/env python3
"""Clean-room procedural Foley .ogg sound synthesizer for OmniStudio packs.

Synthesizes 46 distinct, crisp, non-clipping (-1.5 dBFS peak normalized,
44.1 kHz mono Vorbis .ogg) Minecraft sound effects using NumPy DSP and ffmpeg,
and emits a compliant assets/omnistudio/sounds.json manifest.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import io
import json
import math
from pathlib import Path
import shutil
import subprocess
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
import wave

import numpy as np

SCHEMA_VERSION = "7.0"
NAMESPACE = "omnistudio"
SAMPLE_RATE = 44100
TARGET_PEAK_DBFS = -1.5
TARGET_PEAK_LINEAR = 10.0 ** (TARGET_PEAK_DBFS / 20.0)
OGG_MAGIC = b"OggS"


@dataclass(frozen=True)
class SoundSpec:
    sound_id: str
    category: str
    mc_category: str
    subtitle: str
    duration_sec: float
    default_volume: float = 0.9
    default_pitch: float = 1.0

    @property
    def event_key(self) -> str:
        return f"{self.category}.{self.sound_id}"

    @property
    def event_name(self) -> str:
        return f"{NAMESPACE}:{self.category}.{self.sound_id}"

    @property
    def resource_path(self) -> str:
        return f"{NAMESPACE}:{self.category}/{self.sound_id}"

    @property
    def zip_rel_path(self) -> str:
        return f"assets/{NAMESPACE}/sounds/{self.category}/{self.sound_id}.ogg"


SOUND_SPECS: Tuple[SoundSpec, ...] = (
    # Bosses & Combat (12)
    SoundSpec("katana_draw", "combat", "hostile", "Katana unsheathes", 0.52, 0.92, 1.0),
    SoundSpec("katana_slash_fire", "combat", "hostile", "Blazing blade slices", 0.62, 0.95, 1.0),
    SoundSpec("katana_slash_lightning", "combat", "hostile", "Tempest blade crackles", 0.64, 0.95, 1.0),
    SoundSpec("dragon_roar", "combat", "hostile", "Dragon roars", 1.35, 1.0, 1.0),
    SoundSpec("dragon_frost_breath", "combat", "hostile", "Frost breath surges", 1.15, 0.95, 1.0),
    SoundSpec("dragon_wing_flap", "combat", "hostile", "Dragon wings beat", 0.72, 0.9, 1.0),
    SoundSpec("titan_piston_slam", "combat", "hostile", "Clockwork piston slams", 0.78, 1.0, 1.0),
    SoundSpec("titan_steam_hiss", "combat", "hostile", "Pressurized steam vents", 0.85, 0.88, 1.0),
    SoundSpec("colossus_crystal_shatter", "combat", "hostile", "Crystal monolith shatters", 0.82, 0.96, 1.0),
    SoundSpec("samurai_hitstop_clang", "combat", "hostile", "Steel collides", 0.68, 0.96, 1.0),
    SoundSpec("phoenix_flame_burst", "combat", "hostile", "Solar flames erupt", 0.92, 0.96, 1.0),
    SoundSpec("arachnid_venom_hiss", "combat", "hostile", "Arachnid hisses", 0.70, 0.9, 1.0),
    # Magic, Shrines & Portals (8)
    SoundSpec("arcane_rune_chime", "magic", "ambient", "Arcane rune resonates", 0.95, 0.88, 1.0),
    SoundSpec("arcane_star_cast", "magic", "hostile", "Astral spell discharges", 0.88, 0.92, 1.0),
    SoundSpec("portal_activate_hum", "magic", "block", "Runestone portal hums", 1.25, 0.9, 1.0),
    SoundSpec("portal_vortex_whoosh", "magic", "block", "Portal vortex surges", 0.95, 0.92, 1.0),
    SoundSpec("kitsune_spirit_bell", "magic", "neutral", "Spirit bell rings", 0.86, 0.86, 1.0),
    SoundSpec("sakura_wind_chime", "magic", "ambient", "Sakura chimes drift", 1.05, 0.85, 1.0),
    SoundSpec("seraph_wing_whoosh", "magic", "player", "Seraph wings sweep", 0.68, 0.88, 1.0),
    SoundSpec("throne_ember_flare", "magic", "block", "Throne embers flare", 0.76, 0.88, 1.0),
    # Pets, Plushies & Companions (8)
    SoundSpec("plushie_squeak_hop", "pets", "neutral", "Plushie squeaks", 0.34, 0.82, 1.0),
    SoundSpec("plushie_land_boing", "pets", "neutral", "Plushie bounces", 0.42, 0.82, 1.0),
    SoundSpec("slime_squish_jump", "pets", "neutral", "Slime squishes", 0.38, 0.84, 1.0),
    SoundSpec("slime_water_splash", "pets", "neutral", "Water splashes", 0.54, 0.85, 1.0),
    SoundSpec("fox_happy_yip", "pets", "neutral", "Fox yips happily", 0.36, 0.84, 1.0),
    SoundSpec("fairy_sparkle_cast", "pets", "neutral", "Fairy sparkles", 0.74, 0.86, 1.0),
    SoundSpec("owl_soft_hoot", "pets", "neutral", "Owl hoots softly", 0.58, 0.82, 1.0),
    SoundSpec("stag_antler_chime", "pets", "neutral", "Runed antlers chime", 0.78, 0.86, 1.0),
    # Crops, Relics & UI (8)
    SoundSpec("crop_rustle_sway", "ui", "block", "Crops rustle", 0.44, 0.75, 1.0),
    SoundSpec("crop_grow_pop", "ui", "block", "Crop sprouts", 0.32, 0.82, 1.0),
    SoundSpec("crop_harvest_burst", "ui", "block", "Crop pops free", 0.46, 0.88, 1.0),
    SoundSpec("weapon_flipbook_hum", "ui", "player", "Relic energy hums", 0.84, 0.82, 1.0),
    SoundSpec("relic_equip_shimmer", "ui", "player", "Relic equips", 0.62, 0.86, 1.0),
    SoundSpec("gui_button_click", "ui", "master", "Menu button clicks", 0.22, 0.8, 1.0),
    SoundSpec("gui_tab_switch", "ui", "master", "Menu tab switches", 0.28, 0.8, 1.0),
    SoundSpec("rank_unlock_fanfare", "ui", "master", "Rank badge unlocked", 1.15, 0.92, 1.0),
    # Kill Effects (6)
    SoundSpec("kfx_constellation_ascend", "kill_fx", "player", "Constellation soul ascends", 1.45, 0.95, 1.0),
    SoundSpec("kfx_glacier_shatter", "kill_fx", "player", "Glacier crystal shatters", 1.25, 0.96, 1.0),
    SoundSpec("kfx_sakura_vortex", "kill_fx", "player", "Sakura petals swirl", 1.35, 0.92, 1.0),
    SoundSpec("kfx_reaper_chains", "kill_fx", "player", "Abyssal chains lock", 1.30, 0.96, 1.0),
    SoundSpec("kfx_solar_supernova", "kill_fx", "player", "Solar supernova erupts", 1.40, 0.98, 1.0),
    SoundSpec("kfx_jade_dragon", "kill_fx", "player", "Jade dragon spirit coils", 1.45, 0.94, 1.0),
    # 3D Animated Scenes & Dioramas (4)
    SoundSpec("scene_forge_hammer_clang", "scenes", "block", "Blacksmith hammer rings", 1.15, 0.94, 1.0),
    SoundSpec("scene_tavern_tea_pour", "scenes", "ambient", "Warm tea pours", 1.10, 0.88, 1.0),
    SoundSpec("scene_podium_astrolabe_hum", "scenes", "ambient", "Celestial astrolabe hums", 1.35, 0.90, 1.0),
    SoundSpec("scene_alchemist_cauldron_bubble", "scenes", "block", "Arcane cauldron bubbles", 1.20, 0.90, 1.0),
)

SOUND_SPEC_BY_ID: Dict[str, SoundSpec] = {spec.sound_id: spec for spec in SOUND_SPECS}
SOUND_EVENTS_BY_ID: Dict[str, str] = {spec.sound_id: spec.event_name for spec in SOUND_SPECS}


# ---------------------------------------------------------------------------
# Deterministic NumPy DSP Primitives
# ---------------------------------------------------------------------------


def _rng_for(sound_id: str) -> np.random.Generator:
    digest = hashlib.sha256(f"omnistudio_sfx:{sound_id}".encode("ascii")).digest()
    seed = int.from_bytes(digest[:8], "little")
    return np.random.default_rng(seed)


def _time_grid(duration_sec: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    n = max(1, int(round(duration_sec * sr)))
    return np.arange(n, dtype=np.float64) / float(sr)


def _fft_bandpass(
    x: np.ndarray,
    low_hz: float,
    high_hz: float,
    sr: int = SAMPLE_RATE,
    slope: float = 4.0,
) -> np.ndarray:
    n = len(x)
    freqs = np.fft.rfftfreq(n, d=1.0 / float(sr))
    spec = np.fft.rfft(x)
    gain = np.ones_like(freqs)
    if low_hz > 1.0:
        gain *= 1.0 / np.sqrt(1.0 + np.power(low_hz / np.maximum(freqs, 1e-3), 2.0 * slope))
    if high_hz < sr * 0.49:
        gain *= 1.0 / np.sqrt(1.0 + np.power(freqs / max(high_hz, 1.0), 2.0 * slope))
    gain[0] = 0.0
    return np.fft.irfft(spec * gain, n=n)


def _fft_lowpass(x: np.ndarray, cutoff_hz: float, sr: int = SAMPLE_RATE, slope: float = 3.0) -> np.ndarray:
    return _fft_bandpass(x, 0.0, cutoff_hz, sr=sr, slope=slope)


def _fft_highpass(x: np.ndarray, cutoff_hz: float, sr: int = SAMPLE_RATE, slope: float = 3.0) -> np.ndarray:
    return _fft_bandpass(x, cutoff_hz, sr * 0.495, sr=sr, slope=slope)


def _env_ad(t: np.ndarray, attack: float, decay_rate: float) -> np.ndarray:
    att = np.clip(t / max(attack, 1e-4), 0.0, 1.0)
    dec = np.exp(-np.maximum(0.0, t - attack) * decay_rate)
    return att * dec


def _env_window(t: np.ndarray, t0: float, dur: float, attack_frac: float = 0.15) -> np.ndarray:
    u = (t - t0) / max(dur, 1e-4)
    active = (u >= 0.0) & (u <= 1.0)
    env = np.zeros_like(t)
    ua = u[active]
    att = np.clip(ua / max(attack_frac, 1e-3), 0.0, 1.0)
    rel = np.clip((1.0 - ua) / max(1.0 - attack_frac, 1e-3), 0.0, 1.0)
    env[active] = att * np.power(rel, 1.4)
    return env


def _chirp(t: np.ndarray, f0: float, f1: float, dur: float, exp_curve: bool = True) -> np.ndarray:
    u = np.clip(t / max(dur, 1e-4), 0.0, 1.0)
    if exp_curve and f0 > 0.0 and f1 > 0.0 and abs(f1 - f0) > 1e-3:
        ratio = f1 / f0
        inst_f = f0 * np.power(ratio, u)
    else:
        inst_f = f0 + (f1 - f0) * u
    phase = 2.0 * math.pi * np.cumsum(inst_f) / float(SAMPLE_RATE)
    return np.sin(phase)


def _modal_partials(
    t: np.ndarray,
    base_hz: float,
    ratios: Sequence[Tuple[float, float, float]],
    t_offset: float = 0.0,
) -> np.ndarray:
    """Synthesize decaying metallic/crystal/bell partials: (freq_ratio, amp, decay_rate)."""
    dt = t - t_offset
    mask = dt >= 0.0
    out = np.zeros_like(t)
    if not np.any(mask):
        return out
    dtm = dt[mask]
    acc = np.zeros_like(dtm)
    for ratio, amp, decay in ratios:
        acc += amp * np.sin(2.0 * math.pi * (base_hz * ratio) * dtm) * np.exp(-decay * dtm)
    acc *= np.clip(dtm / 0.0025, 0.0, 1.0)
    out[mask] = acc
    return out


def _add_short_reverb(x: np.ndarray, taps_ms: Sequence[Tuple[float, float]]) -> np.ndarray:
    out = x.copy()
    n = len(x)
    for delay_ms, gain in taps_ms:
        d = int(round(delay_ms * SAMPLE_RATE / 1000.0))
        if 0 < d < n:
            out[d:] += x[:-d] * gain
    return out


def _master_signal(raw: np.ndarray, target_peak: float = TARGET_PEAK_LINEAR) -> Tuple[np.ndarray, float]:
    """Remove DC offset, apply smooth edge fades, soft-limit, and peak-normalize to -1.5 dBFS."""
    sig = np.asarray(raw, dtype=np.float64)
    sig = np.nan_to_num(sig, nan=0.0, posinf=0.0, neginf=0.0)
    sig = sig - float(np.mean(sig))
    # Remove sub-25 Hz DC rumble
    sig = _fft_highpass(sig, 25.0, slope=2.0)

    n = len(sig)
    fade_in = min(int(0.004 * SAMPLE_RATE), n // 8)
    fade_out = min(int(0.028 * SAMPLE_RATE), n // 4)
    if fade_in > 1:
        sig[:fade_in] *= np.linspace(0.0, 1.0, fade_in)
    if fade_out > 1:
        sig[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)

    # Gentle saturation safety then exact peak scaling to -1.5 dBFS
    max_abs = float(np.max(np.abs(sig))) if n > 0 else 0.0
    if max_abs < 1e-9:
        sig = np.sin(2.0 * math.pi * 440.0 * _time_grid(n / float(SAMPLE_RATE))) * 0.1
        max_abs = float(np.max(np.abs(sig)))
    sig = np.tanh((sig / max_abs) * 1.15)
    peak_after = float(np.max(np.abs(sig)))
    sig = sig * (target_peak / max(peak_after, 1e-9))
    peak_dbfs = 20.0 * math.log10(max(float(np.max(np.abs(sig))), 1e-9))
    return sig, round(peak_dbfs, 3)


# ---------------------------------------------------------------------------
# 36 Distinct Procedural Foley Synthesizers
# ---------------------------------------------------------------------------


def _synth_katana_draw(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    scrape = _fft_bandpass(noise, 2400.0, 7600.0) * _env_ad(t, 0.06, 5.2)
    ring = _chirp(t, 1420.0, 2980.0, 0.42) * _env_ad(t, 0.03, 6.0) * 0.45
    shing = _modal_partials(
        t,
        1860.0,
        ((1.0, 0.5, 5.5), (1.53, 0.35, 7.0), (2.37, 0.25, 9.0), (3.12, 0.16, 12.0)),
        t_offset=0.14,
    )
    return _add_short_reverb(scrape * 0.65 + ring + shing * 0.85, ((19.0, 0.22), (43.0, 0.12)))


def _synth_katana_slash_fire(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    whoosh = _fft_bandpass(noise, 420.0, 3400.0) * _env_window(t, 0.0, 0.28, 0.25)
    fire_crackle = _fft_bandpass(noise, 1100.0, 6200.0) * (0.45 + 0.55 * np.abs(np.sin(2.0 * math.pi * 24.0 * t)))
    fire_body = _fft_lowpass(noise, 480.0) * _env_window(t, 0.08, 0.52, 0.18) * 1.1
    blade = _chirp(t, 1250.0, 380.0, 0.26) * _env_ad(t, 0.015, 9.0) * 0.6
    return whoosh * 0.9 + fire_body + fire_crackle * _env_window(t, 0.08, 0.50, 0.15) * 0.55 + blade


def _synth_katana_slash_lightning(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    slice_s = _chirp(t, 2600.0, 620.0, 0.22) * _env_ad(t, 0.008, 10.5) * 0.75
    zap_mod = np.sign(np.sin(2.0 * math.pi * 68.0 * t + 3.0 * np.sin(2.0 * math.pi * 17.0 * t)))
    crackle = _fft_bandpass(noise * (0.5 + 0.5 * zap_mod), 1800.0, 9500.0) * _env_ad(t, 0.01, 5.5)
    sub_boom = _chirp(t, 180.0, 52.0, 0.45) * _env_ad(t, 0.02, 5.0) * 0.85
    return _add_short_reverb(slice_s + crackle * 0.85 + sub_boom, ((23.0, 0.25), (57.0, 0.14)))


def _synth_dragon_roar(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    f_pitch = 108.0 + 34.0 * np.exp(-t * 2.2) - 28.0 * (t / max(t[-1], 0.1))
    phase = 2.0 * math.pi * np.cumsum(f_pitch) / float(SAMPLE_RATE)
    growl = np.tanh(2.4 * (np.sin(phase) + 0.65 * np.sin(2.0 * phase) + 0.42 * np.sin(3.0 * phase)))
    sub = np.sin(0.5 * phase) * 0.6
    breath = _fft_bandpass(noise, 180.0, 1450.0) * (0.65 + 0.35 * np.sin(2.0 * math.pi * 22.0 * t))
    env = _env_window(t, 0.0, float(t[-1]), 0.14)
    return _add_short_reverb((growl * 0.85 + sub + breath * 0.9) * env, ((31.0, 0.28), (68.0, 0.18), (112.0, 0.1)))


def _synth_dragon_frost_breath(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    gale = _fft_bandpass(noise, 600.0, 5600.0) * _env_window(t, 0.0, float(t[-1]), 0.18)
    howl = _chirp(t, 920.0, 520.0, float(t[-1])) * _env_window(t, 0.05, 0.95, 0.25) * 0.32
    ice = np.zeros_like(t)
    for k in range(9):
        t0 = 0.08 + k * 0.095
        base = 2100.0 + float(rng.uniform(-350.0, 900.0))
        ice += _modal_partials(t, base, ((1.0, 0.26, 14.0), (1.71, 0.16, 18.0)), t_offset=t0)
    return _add_short_reverb(gale * 0.85 + howl + ice * 0.75, ((27.0, 0.22), (59.0, 0.12)))


def _synth_dragon_wing_flap(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    thump = _chirp(t, 135.0, 46.0, 0.48) * _env_window(t, 0.04, 0.45, 0.28) * 1.15
    gust = _fft_bandpass(noise, 95.0, 780.0) * _env_window(t, 0.0, 0.68, 0.32) * 0.95
    leather = _fft_bandpass(noise, 850.0, 2200.0) * _env_window(t, 0.12, 0.24, 0.3) * 0.35
    return thump + gust + leather


def _synth_titan_piston_slam(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    drop = _chirp(t, 195.0, 38.0, 0.52) * _env_ad(t, 0.006, 5.8) * 1.1
    anvil = _modal_partials(
        t,
        340.0,
        ((1.0, 0.55, 6.2), (1.47, 0.38, 7.8), (2.23, 0.28, 10.5), (3.62, 0.2, 13.0)),
        t_offset=0.01,
    )
    crunch = _fft_bandpass(noise, 240.0, 2600.0) * _env_ad(t, 0.004, 14.0) * 0.8
    return _add_short_reverb(drop + anvil * 0.75 + crunch, ((29.0, 0.24), (64.0, 0.12)))


def _synth_titan_steam_hiss(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    hiss = _fft_bandpass(noise, 2200.0, 10500.0) * _env_window(t, 0.0, float(t[-1]), 0.08)
    valve = _modal_partials(t, 640.0, ((1.0, 0.4, 24.0), (1.89, 0.25, 28.0)), t_offset=0.0)
    pressure = _fft_bandpass(noise, 700.0, 2100.0) * _env_ad(t, 0.03, 3.8) * 0.45
    return hiss * 0.88 + valve * 0.6 + pressure


def _synth_colossus_crystal_shatter(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    impact = _fft_bandpass(noise, 800.0, 6800.0) * _env_ad(t, 0.003, 18.0) * 0.75
    shards = np.zeros_like(t)
    for k in range(14):
        t0 = 0.015 + float(rng.uniform(0.0, 0.42))
        freq = float(rng.uniform(1650.0, 5200.0))
        shards += _modal_partials(
            t,
            freq,
            ((1.0, 0.32, 10.0), (1.63, 0.2, 14.0), (2.41, 0.12, 18.0)),
            t_offset=t0,
        )
    sub = _chirp(t, 160.0, 62.0, 0.28) * _env_ad(t, 0.005, 8.5) * 0.65
    return _add_short_reverb(impact + shards * 0.65 + sub, ((21.0, 0.26), (48.0, 0.16)))


def _synth_samurai_hitstop_clang(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    spark = _fft_highpass(noise, 2800.0) * _env_ad(t, 0.002, 22.0) * 0.65
    steel = _modal_partials(
        t,
        920.0,
        ((1.0, 0.62, 4.2), (1.58, 0.48, 5.2), (2.31, 0.36, 6.8), (3.47, 0.25, 9.0), (4.82, 0.16, 12.0)),
        t_offset=0.0,
    )
    punch = _chirp(t, 280.0, 75.0, 0.16) * _env_ad(t, 0.002, 14.0) * 0.7
    return _add_short_reverb(spark + steel * 0.9 + punch, ((17.0, 0.25), (39.0, 0.14)))


def _synth_phoenix_flame_burst(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    boom = _chirp(t, 210.0, 48.0, 0.55) * _env_ad(t, 0.012, 4.8) * 1.05
    flare = _fft_bandpass(noise, 260.0, 3800.0) * _env_window(t, 0.02, 0.86, 0.12) * 0.95
    screech = _chirp(t, 1450.0, 2100.0, 0.42) * _env_window(t, 0.04, 0.42, 0.2) * 0.3
    return _add_short_reverb(boom + flare + screech, ((26.0, 0.22), (55.0, 0.14)))


def _synth_arachnid_venom_hiss(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    hiss = _fft_bandpass(noise, 2600.0, 9200.0) * _env_window(t, 0.04, 0.62, 0.14)
    clicks = np.zeros_like(t)
    for t0 in (0.0, 0.055, 0.11):
        clicks += _modal_partials(t, 1280.0, ((1.0, 0.5, 42.0), (1.92, 0.3, 52.0)), t_offset=t0)
    bubble = _chirp(t, 480.0, 1250.0, 0.35) * np.sin(2.0 * math.pi * 26.0 * t) * _env_window(t, 0.18, 0.42, 0.2) * 0.28
    return hiss * 0.85 + clicks * 0.7 + bubble


def _synth_arcane_rune_chime(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    notes = (523.25, 659.25, 783.99, 1046.5)
    out = np.zeros_like(t)
    for idx, hz in enumerate(notes):
        out += _modal_partials(
            t,
            hz,
            ((1.0, 0.55, 3.2), (2.0, 0.25, 4.8), (3.01, 0.14, 6.5)),
            t_offset=idx * 0.075,
        )
    shimmer = _fft_bandpass(rng.standard_normal(len(t)), 3200.0, 8200.0) * _env_window(t, 0.05, 0.65, 0.25) * 0.12
    return _add_short_reverb(out + shimmer, ((35.0, 0.3), (78.0, 0.18)))


def _synth_arcane_star_cast(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    rise = _chirp(t, 340.0, 1760.0, 0.42) * _env_window(t, 0.0, 0.44, 0.4) * 0.65
    burst = _modal_partials(
        t,
        880.0,
        ((1.0, 0.55, 4.5), (1.5, 0.42, 5.5), (2.0, 0.3, 6.8), (2.5, 0.2, 8.2)),
        t_offset=0.36,
    )
    whoosh = _fft_bandpass(noise, 1200.0, 6800.0) * _env_window(t, 0.32, 0.52, 0.15) * 0.5
    return _add_short_reverb(rise + burst + whoosh, ((29.0, 0.28), (66.0, 0.16)))


def _synth_portal_activate_hum(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    wob = 1.0 + 0.015 * np.sin(2.0 * math.pi * 4.5 * t)
    f0 = 110.0 * wob
    ph = 2.0 * math.pi * np.cumsum(f0) / float(SAMPLE_RATE)
    drone = (0.65 * np.sin(ph) + 0.4 * np.sin(1.5 * ph) + 0.25 * np.sin(2.0 * ph) + 0.18 * np.sin(3.0 * ph))
    air = _fft_bandpass(noise, 300.0, 1400.0) * 0.22
    env = _env_window(t, 0.0, float(t[-1]), 0.28)
    return _add_short_reverb((drone + air) * env, ((42.0, 0.28), (94.0, 0.16)))


def _synth_portal_vortex_whoosh(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    swirl = _fft_bandpass(noise, 220.0, 3200.0) * (0.65 + 0.35 * np.sin(2.0 * math.pi * 7.0 * t))
    sweep = _chirp(t, 160.0, 680.0, 0.48) * _env_window(t, 0.0, 0.52, 0.35) * 0.5
    drop = _chirp(t, 640.0, 110.0, 0.45) * _env_window(t, 0.42, 0.50, 0.2) * 0.55
    return _add_short_reverb(swirl * _env_window(t, 0.0, float(t[-1]), 0.24) * 0.8 + sweep + drop, ((33.0, 0.26), (72.0, 0.14)))


def _synth_kitsune_spirit_bell(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    bell1 = _modal_partials(
        t,
        1318.5,
        ((1.0, 0.62, 3.6), (2.02, 0.34, 5.2), (2.76, 0.22, 6.8), (4.12, 0.12, 9.0)),
        t_offset=0.0,
    )
    bell2 = _modal_partials(
        t,
        1567.98,
        ((1.0, 0.45, 4.2), (2.01, 0.22, 6.0)),
        t_offset=0.14,
    )
    wisps = _fft_bandpass(rng.standard_normal(len(t)), 2400.0, 6200.0) * _env_window(t, 0.0, 0.5, 0.2) * 0.1
    return _add_short_reverb(bell1 + bell2 + wisps, ((30.0, 0.3), (68.0, 0.18)))


def _synth_sakura_wind_chime(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    pentatonic = (1046.5, 1174.66, 1318.51, 1567.98, 1760.0)
    out = np.zeros_like(t)
    for idx, hz in enumerate(pentatonic):
        out += _modal_partials(
            t,
            hz,
            ((1.0, 0.42, 4.0), (2.42, 0.18, 7.5)),
            t_offset=0.03 + idx * 0.11,
        )
    breeze = _fft_bandpass(rng.standard_normal(len(t)), 900.0, 3200.0) * _env_window(t, 0.0, float(t[-1]), 0.35) * 0.24
    return _add_short_reverb(out + breeze, ((38.0, 0.28), (82.0, 0.16)))


def _synth_seraph_wing_whoosh(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    feather_air = _fft_bandpass(noise, 380.0, 3200.0) * _env_window(t, 0.0, 0.62, 0.3) * 0.9
    halo = _modal_partials(
        t,
        1174.66,
        ((1.0, 0.32, 5.2), (1.5, 0.24, 6.5), (2.0, 0.16, 8.0)),
        t_offset=0.06,
    )
    return _add_short_reverb(feather_air + halo * 0.7, ((24.0, 0.24), (54.0, 0.14)))


def _synth_throne_ember_flare(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    ignite = _fft_bandpass(noise, 180.0, 2400.0) * _env_window(t, 0.0, 0.72, 0.16) * 0.95
    low = _chirp(t, 145.0, 62.0, 0.42) * _env_ad(t, 0.02, 5.5) * 0.7
    sparks = _fft_bandpass(noise, 3200.0, 8800.0) * np.power(np.maximum(0.0, np.sin(2.0 * math.pi * 31.0 * t)), 4.0)
    return ignite + low + sparks * _env_window(t, 0.08, 0.62, 0.2) * 0.45


def _synth_plushie_squeak_hop(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    squeak = _chirp(t, 760.0, 1680.0, 0.16) * _env_window(t, 0.0, 0.19, 0.22)
    chirp2 = _chirp(t, 1420.0, 1080.0, 0.16) * _env_window(t, 0.13, 0.18, 0.25) * 0.65
    puff = _fft_bandpass(rng.standard_normal(len(t)), 1200.0, 3800.0) * _env_window(t, 0.0, 0.12, 0.3) * 0.18
    return squeak + chirp2 + puff


def _synth_plushie_land_boing(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    _ = rng
    wob = 240.0 + 185.0 * np.exp(-t * 7.0) + 55.0 * np.sin(2.0 * math.pi * 16.0 * t) * np.exp(-t * 5.0)
    ph = 2.0 * math.pi * np.cumsum(wob) / float(SAMPLE_RATE)
    boing = (np.sin(ph) + 0.3 * np.sin(2.0 * ph)) * _env_ad(t, 0.008, 6.2)
    thud = _chirp(t, 150.0, 68.0, 0.12) * _env_ad(t, 0.004, 16.0) * 0.55
    return boing + thud


def _synth_slime_squish_jump(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    bloop = _chirp(t, 210.0, 740.0, 0.22) * _env_window(t, 0.0, 0.26, 0.2) * 0.85
    pop = _chirp(t, 520.0, 980.0, 0.12) * _env_window(t, 0.16, 0.16, 0.2) * 0.5
    wet = _fft_bandpass(noise, 600.0, 2800.0) * _env_window(t, 0.02, 0.28, 0.25) * 0.45
    return bloop + pop + wet


def _synth_slime_water_splash(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    splash = _fft_bandpass(noise, 550.0, 5200.0) * _env_ad(t, 0.015, 6.2) * 0.9
    drops = np.zeros_like(t)
    for k in range(6):
        t0 = 0.04 + k * 0.065
        f0 = 420.0 + float(rng.uniform(0.0, 320.0))
        drops += _chirp(np.maximum(0.0, t - t0), f0, f0 * 1.9, 0.07) * _env_window(t, t0, 0.08, 0.2) * 0.35
    return splash + drops


def _synth_fox_happy_yip(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    _ = rng
    yip1 = _chirp(t, 680.0, 1560.0, 0.13) * _env_window(t, 0.0, 0.15, 0.25)
    yip2 = _chirp(np.maximum(0.0, t - 0.15), 820.0, 1780.0, 0.15) * _env_window(t, 0.15, 0.18, 0.25)
    overtone = np.sin(2.0 * math.pi * 2400.0 * t) * _env_window(t, 0.17, 0.12, 0.3) * 0.22
    return yip1 * 0.8 + yip2 * 0.95 + overtone


def _synth_fairy_sparkle_cast(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    notes = (1318.51, 1567.98, 1975.53, 2637.02, 3135.96)
    out = np.zeros_like(t)
    for idx, hz in enumerate(notes):
        out += _modal_partials(t, hz, ((1.0, 0.42, 6.2), (2.0, 0.18, 9.0)), t_offset=idx * 0.065)
    dust = _fft_bandpass(rng.standard_normal(len(t)), 4200.0, 10500.0) * _env_window(t, 0.04, 0.58, 0.2) * 0.18
    return _add_short_reverb(out + dust, ((26.0, 0.28), (58.0, 0.16)))


def _synth_owl_soft_hoot(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    h1 = _chirp(t, 440.0, 375.0, 0.18) * _env_window(t, 0.0, 0.20, 0.3) * 0.72
    h2 = _chirp(np.maximum(0.0, t - 0.22), 415.0, 345.0, 0.30) * _env_window(t, 0.22, 0.34, 0.25) * 0.95
    breath = _fft_bandpass(rng.standard_normal(len(t)), 350.0, 1100.0) * _env_window(t, 0.02, 0.50, 0.3) * 0.14
    return _add_short_reverb(h1 + h2 + breath, ((32.0, 0.22), (70.0, 0.12)))


def _synth_stag_antler_chime(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    _ = rng
    ch1 = _modal_partials(t, 783.99, ((1.0, 0.55, 3.8), (1.5, 0.32, 5.2), (2.72, 0.2, 7.2)), t_offset=0.0)
    ch2 = _modal_partials(t, 1174.66, ((1.0, 0.42, 4.4), (2.01, 0.22, 6.5)), t_offset=0.11)
    hoof = _chirp(t, 165.0, 64.0, 0.12) * _env_ad(t, 0.005, 16.0) * 0.35
    return _add_short_reverb(ch1 + ch2 + hoof, ((28.0, 0.28), (62.0, 0.16)))


def _synth_crop_rustle_sway(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    leaf = _fft_bandpass(noise, 1800.0, 7400.0) * (0.55 + 0.45 * np.sin(2.0 * math.pi * 11.0 * t))
    soft = _fft_bandpass(noise, 550.0, 1600.0) * 0.3
    return (leaf + soft) * _env_window(t, 0.0, float(t[-1]), 0.28)


def _synth_crop_grow_pop(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    _ = rng
    pop = _chirp(t, 280.0, 880.0, 0.12) * _env_window(t, 0.0, 0.15, 0.18) * 0.9
    chime = _modal_partials(t, 1046.5, ((1.0, 0.4, 9.5), (1.5, 0.22, 12.0)), t_offset=0.06)
    return pop + chime


def _synth_crop_harvest_burst(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    pop = _chirp(t, 320.0, 1180.0, 0.14) * _env_window(t, 0.0, 0.16, 0.15) * 0.85
    burst = _fft_bandpass(noise, 1400.0, 6400.0) * _env_ad(t, 0.006, 12.0) * 0.55
    sparkle = _modal_partials(t, 1318.51, ((1.0, 0.38, 7.5), (1.25, 0.3, 8.5), (1.5, 0.24, 9.5)), t_offset=0.07)
    return pop + burst + sparkle


def _synth_weapon_flipbook_hum(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    _ = rng
    f_mod = 220.0 + 18.0 * np.sin(2.0 * math.pi * 6.0 * t)
    ph = 2.0 * math.pi * np.cumsum(f_mod) / float(SAMPLE_RATE)
    hum = (0.55 * np.sin(ph) + 0.32 * np.sin(2.0 * ph) + 0.2 * np.sin(3.0 * ph))
    shimmer = np.sin(2.0 * math.pi * 880.0 * t) * (0.5 + 0.5 * np.sin(2.0 * math.pi * 8.0 * t)) * 0.24
    return (hum + shimmer) * _env_window(t, 0.0, float(t[-1]), 0.22)


def _synth_relic_equip_shimmer(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    _ = rng
    notes = (659.25, 987.77, 1318.51)
    out = np.zeros_like(t)
    for idx, hz in enumerate(notes):
        out += _modal_partials(t, hz, ((1.0, 0.5, 6.0), (2.0, 0.25, 8.5)), t_offset=idx * 0.055)
    clasp = _modal_partials(t, 440.0, ((1.0, 0.38, 18.0), (1.62, 0.24, 22.0)), t_offset=0.0)
    return _add_short_reverb(out + clasp, ((22.0, 0.24), (48.0, 0.14)))


def _synth_gui_button_click(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    tick = _fft_bandpass(noise, 1800.0, 7200.0) * _env_ad(t, 0.001, 48.0) * 0.7
    tone = _modal_partials(t, 980.0, ((1.0, 0.55, 28.0), (1.5, 0.32, 34.0)), t_offset=0.0)
    return tick + tone


def _synth_gui_tab_switch(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    swish = _fft_bandpass(noise, 1200.0, 5200.0) * _env_window(t, 0.0, 0.14, 0.3) * 0.55
    step1 = _modal_partials(t, 740.0, ((1.0, 0.45, 26.0),), t_offset=0.0)
    step2 = _modal_partials(t, 1110.0, ((1.0, 0.5, 22.0),), t_offset=0.065)
    return swish + step1 + step2


def _synth_rank_unlock_fanfare(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    _ = rng
    chord = (
        (523.25, 0.00),
        (659.25, 0.11),
        (783.99, 0.22),
        (1046.50, 0.34),
        (1318.51, 0.46),
    )
    out = np.zeros_like(t)
    for hz, t0 in chord:
        out += _modal_partials(
            t,
            hz,
            ((1.0, 0.52, 2.8), (2.0, 0.26, 4.2), (3.0, 0.14, 5.8)),
            t_offset=t0,
        )
    return _add_short_reverb(out, ((32.0, 0.3), (74.0, 0.18)))


def _synth_kfx_constellation_ascend(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    swell = _chirp(t, 160.0, 640.0, 0.85) * _env_window(t, 0.0, 0.95, 0.35) * 0.55
    arp = np.zeros_like(t)
    for idx, hz in enumerate((523.25, 659.25, 783.99, 1046.5, 1318.51, 1567.98)):
        arp += _modal_partials(
            t, hz, ((1.0, 0.48, 3.4), (2.0, 0.24, 5.2), (3.01, 0.14, 7.0)), t_offset=0.08 + idx * 0.11
        )
    shimmer = _fft_bandpass(noise, 3400.0, 9200.0) * _env_window(t, 0.22, 1.10, 0.25) * 0.22
    return _add_short_reverb(swell + arp + shimmer, ((38.0, 0.32), (82.0, 0.20), (134.0, 0.11)))


def _synth_kfx_glacier_shatter(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    crack = _chirp(t, 240.0, 48.0, 0.32) * _env_ad(t, 0.005, 7.5) * 0.95
    gale = _fft_bandpass(noise, 900.0, 6800.0) * _env_window(t, 0.02, 0.95, 0.12) * 0.65
    shards = np.zeros_like(t)
    for k in range(18):
        t0 = 0.04 + float(rng.uniform(0.0, 0.68))
        hz = float(rng.uniform(1800.0, 5600.0))
        shards += _modal_partials(
            t, hz, ((1.0, 0.30, 10.5), (1.68, 0.18, 14.0), (2.53, 0.11, 18.0)), t_offset=t0
        )
    return _add_short_reverb(crack + gale + shards * 0.62, ((24.0, 0.26), (56.0, 0.16)))


def _synth_kfx_sakura_vortex(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    swirl_mod = 0.55 + 0.45 * np.sin(2.0 * math.pi * 4.5 * t)
    breeze = _fft_bandpass(noise, 750.0, 4600.0) * swirl_mod * _env_window(t, 0.0, float(t[-1]), 0.22) * 0.52
    chimes = np.zeros_like(t)
    for idx, hz in enumerate((587.33, 659.25, 880.0, 1174.66, 1318.51, 1760.0)):
        chimes += _modal_partials(
            t, hz, ((1.0, 0.45, 3.6), (2.42, 0.22, 6.2), (3.85, 0.12, 8.8)), t_offset=0.06 + idx * 0.13
        )
    return _add_short_reverb(breeze + chimes * 0.85, ((31.0, 0.28), (69.0, 0.17)))


def _synth_kfx_reaper_chains(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    clanks = np.zeros_like(t)
    for idx, t0 in enumerate((0.02, 0.14, 0.26, 0.38)):
        base = 760.0 + idx * 95.0
        clanks += _modal_partials(
            t, base, ((1.0, 0.45, 11.0), (1.73, 0.34, 14.0), (2.67, 0.22, 18.0)), t_offset=t0
        )
    scythe = _chirp(t, 2200.0, 290.0, 0.45) * _env_window(t, 0.34, 0.52, 0.15) * 0.78
    void_sub = _chirp(t, 135.0, 42.0, 0.95) * _env_window(t, 0.28, 0.95, 0.18) * 0.90
    whoosh = _fft_bandpass(noise, 320.0, 2900.0) * _env_window(t, 0.32, 0.65, 0.18) * 0.55
    return _add_short_reverb(clanks * 0.75 + scythe + void_sub + whoosh, ((28.0, 0.26), (64.0, 0.16)))


def _synth_kfx_solar_supernova(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    implode = _chirp(t, 920.0, 140.0, 0.34) * _env_window(t, 0.0, 0.36, 0.3) * 0.72
    boom = _chirp(t, 220.0, 38.0, 0.85) * _env_window(t, 0.32, 1.02, 0.05) * 1.15
    roar = _fft_bandpass(noise, 180.0, 4200.0) * _env_window(t, 0.32, 1.00, 0.08) * 0.85
    chord = np.zeros_like(t)
    for hz in (440.0, 659.25, 880.0, 1318.51):
        chord += _modal_partials(t, hz, ((1.0, 0.32, 2.8), (2.0, 0.16, 4.5)), t_offset=0.36)
    return _add_short_reverb(implode + boom + roar + chord * 0.65, ((34.0, 0.30), (76.0, 0.18)))


def _synth_kfx_jade_dragon(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    gong = _modal_partials(
        t, 220.0, ((1.0, 0.62, 1.9), (1.41, 0.40, 2.6), (2.12, 0.28, 3.8), (3.18, 0.18, 5.2)), t_offset=0.02
    )
    coil_whoosh = _fft_bandpass(noise, 340.0, 2600.0) * (0.6 + 0.4 * np.sin(2.0 * math.pi * 3.8 * t))
    coil_whoosh *= _env_window(t, 0.08, 1.25, 0.25) * 0.55
    jade_bells = np.zeros_like(t)
    for idx, hz in enumerate((523.25, 587.33, 783.99, 1046.5, 1174.66)):
        jade_bells += _modal_partials(
            t, hz, ((1.0, 0.36, 4.0), (2.0, 0.18, 5.8)), t_offset=0.20 + idx * 0.14
        )
    return _add_short_reverb(gong * 0.85 + coil_whoosh + jade_bells * 0.72, ((36.0, 0.28), (79.0, 0.18)))


def _synth_scene_forge_hammer_clang(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    clang1 = _modal_partials(
        t, 840.0, ((1.0, 0.65, 3.6), (1.59, 0.46, 4.8), (2.34, 0.34, 6.2), (3.51, 0.22, 8.5)), t_offset=0.02
    )
    clang2 = _modal_partials(
        t, 865.0, ((1.0, 0.52, 4.2), (1.59, 0.38, 5.4), (2.34, 0.28, 7.0)), t_offset=0.56
    )
    sparks = _fft_highpass(noise, 3200.0) * (_env_ad(t - 0.02, 0.002, 18.0) * (t >= 0.02) + _env_ad(t - 0.56, 0.002, 18.0) * (t >= 0.56)) * 0.45
    hearth = _fft_lowpass(noise, 380.0) * _env_window(t, 0.0, float(t[-1]), 0.15) * 0.28
    return _add_short_reverb(clang1 + clang2 * 0.85 + sparks + hearth, ((21.0, 0.24), (49.0, 0.14)))


def _synth_scene_tavern_tea_pour(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    pour = _fft_bandpass(noise, 900.0, 4200.0) * _env_window(t, 0.02, 0.82, 0.18) * 0.52
    bubbles = np.zeros_like(t)
    for k in range(11):
        t0 = 0.06 + k * 0.065
        f0 = 420.0 + k * 42.0
        bubbles += _chirp(np.maximum(0.0, t - t0), f0, f0 * 1.48, 0.055) * _env_window(t, t0, 0.06, 0.22) * 0.32
    clink = _modal_partials(t, 1680.0, ((1.0, 0.48, 9.0), (2.18, 0.25, 13.0)), t_offset=0.80)
    return _add_short_reverb(pour + bubbles + clink * 0.85, ((18.0, 0.20), (41.0, 0.10)))


def _synth_scene_podium_astrolabe_hum(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    _ = rng
    env = _env_window(t, 0.0, float(t[-1]), 0.24)
    chord = (
        0.48 * np.sin(2.0 * math.pi * 220.0 * t)
        + 0.36 * np.sin(2.0 * math.pi * 329.63 * t)
        + 0.28 * np.sin(2.0 * math.pi * 440.0 * t)
        + 0.20 * np.sin(2.0 * math.pi * 659.25 * t)
    ) * (0.85 + 0.15 * np.sin(2.0 * math.pi * 3.0 * t)) * env
    ticks = np.zeros_like(t)
    for k in range(5):
        ticks += _modal_partials(t, 1318.51, ((1.0, 0.28, 12.0), (1.5, 0.16, 16.0)), t_offset=0.12 + k * 0.22)
    return _add_short_reverb(chord + ticks * 0.72, ((42.0, 0.30), (94.0, 0.18)))


def _synth_scene_alchemist_cauldron_bubble(t: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    noise = rng.standard_normal(len(t))
    fizz = _fft_bandpass(noise, 1800.0, 7400.0) * _env_window(t, 0.0, float(t[-1]), 0.2) * 0.36
    bloops = np.zeros_like(t)
    for k in range(9):
        t0 = 0.05 + k * 0.115
        f0 = float(rng.uniform(220.0, 520.0))
        bloops += _chirp(np.maximum(0.0, t - t0), f0, f0 * 1.95, 0.08) * _env_window(t, t0, 0.085, 0.20) * 0.62
    alembic = _modal_partials(t, 1174.66, ((1.0, 0.36, 7.5), (1.5, 0.22, 10.0)), t_offset=0.45)
    return _add_short_reverb(fizz + bloops + alembic * 0.65, ((25.0, 0.24), (58.0, 0.13)))


_SYNTH_DISPATCH: Dict[str, Callable[[np.ndarray, np.random.Generator], np.ndarray]] = {
    "katana_draw": _synth_katana_draw,
    "katana_slash_fire": _synth_katana_slash_fire,
    "katana_slash_lightning": _synth_katana_slash_lightning,
    "dragon_roar": _synth_dragon_roar,
    "dragon_frost_breath": _synth_dragon_frost_breath,
    "dragon_wing_flap": _synth_dragon_wing_flap,
    "titan_piston_slam": _synth_titan_piston_slam,
    "titan_steam_hiss": _synth_titan_steam_hiss,
    "colossus_crystal_shatter": _synth_colossus_crystal_shatter,
    "samurai_hitstop_clang": _synth_samurai_hitstop_clang,
    "phoenix_flame_burst": _synth_phoenix_flame_burst,
    "arachnid_venom_hiss": _synth_arachnid_venom_hiss,
    "arcane_rune_chime": _synth_arcane_rune_chime,
    "arcane_star_cast": _synth_arcane_star_cast,
    "portal_activate_hum": _synth_portal_activate_hum,
    "portal_vortex_whoosh": _synth_portal_vortex_whoosh,
    "kitsune_spirit_bell": _synth_kitsune_spirit_bell,
    "sakura_wind_chime": _synth_sakura_wind_chime,
    "seraph_wing_whoosh": _synth_seraph_wing_whoosh,
    "throne_ember_flare": _synth_throne_ember_flare,
    "plushie_squeak_hop": _synth_plushie_squeak_hop,
    "plushie_land_boing": _synth_plushie_land_boing,
    "slime_squish_jump": _synth_slime_squish_jump,
    "slime_water_splash": _synth_slime_water_splash,
    "fox_happy_yip": _synth_fox_happy_yip,
    "fairy_sparkle_cast": _synth_fairy_sparkle_cast,
    "owl_soft_hoot": _synth_owl_soft_hoot,
    "stag_antler_chime": _synth_stag_antler_chime,
    "crop_rustle_sway": _synth_crop_rustle_sway,
    "crop_grow_pop": _synth_crop_grow_pop,
    "crop_harvest_burst": _synth_crop_harvest_burst,
    "weapon_flipbook_hum": _synth_weapon_flipbook_hum,
    "relic_equip_shimmer": _synth_relic_equip_shimmer,
    "gui_button_click": _synth_gui_button_click,
    "gui_tab_switch": _synth_gui_tab_switch,
    "rank_unlock_fanfare": _synth_rank_unlock_fanfare,
    "kfx_constellation_ascend": _synth_kfx_constellation_ascend,
    "kfx_glacier_shatter": _synth_kfx_glacier_shatter,
    "kfx_sakura_vortex": _synth_kfx_sakura_vortex,
    "kfx_reaper_chains": _synth_kfx_reaper_chains,
    "kfx_solar_supernova": _synth_kfx_solar_supernova,
    "kfx_jade_dragon": _synth_kfx_jade_dragon,
    "scene_forge_hammer_clang": _synth_scene_forge_hammer_clang,
    "scene_tavern_tea_pour": _synth_scene_tavern_tea_pour,
    "scene_podium_astrolabe_hum": _synth_scene_podium_astrolabe_hum,
    "scene_alchemist_cauldron_bubble": _synth_scene_alchemist_cauldron_bubble,
}


# ---------------------------------------------------------------------------
# Public Encoding & Pack Compilation APIs
# ---------------------------------------------------------------------------


def encode_pcm16_ogg_vorbis(samples: np.ndarray, sample_rate: int = SAMPLE_RATE) -> bytes:
    """Encode float64 mono waveform [-1.0, 1.0] into 44.1 kHz mono Vorbis .ogg via ffmpeg."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg binary not found in PATH; required for .ogg synthesis")

    clipped = np.clip(samples, -1.0, 1.0)
    pcm16 = np.rint(clipped * 32767.0).astype("<i2")
    wav_buf = io.BytesIO()
    with wave.open(wav_buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(int(sample_rate))
        wf.writeframes(pcm16.tobytes())

    proc = subprocess.run(
        [
            ffmpeg_bin,
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "wav",
            "-i",
            "pipe:0",
            "-c:a",
            "libvorbis",
            "-q:a",
            "4",
            "-ar",
            str(int(sample_rate)),
            "-ac",
            "1",
            "-f",
            "ogg",
            "pipe:1",
        ],
        input=wav_buf.getvalue(),
        capture_output=True,
        check=True,
    )
    ogg_bytes = proc.stdout
    if not ogg_bytes.startswith(OGG_MAGIC) or len(ogg_bytes) <= 1000:
        raise RuntimeError(
            f"Invalid Ogg Vorbis output from ffmpeg: len={len(ogg_bytes)}, magic={ogg_bytes[:4]!r}"
        )
    return ogg_bytes


def synthesize_sound(sound_id: str) -> Tuple[bytes, Dict[str, Any]]:
    """Synthesize one custom procedural Foley .ogg sound by ID and return (ogg_bytes, metrics)."""
    spec = SOUND_SPEC_BY_ID.get(sound_id)
    if spec is None:
        raise KeyError(f"Unknown sound_id '{sound_id}'. Valid: {sorted(SOUND_SPEC_BY_ID)}")
    synth_fn = _SYNTH_DISPATCH[sound_id]
    t = _time_grid(spec.duration_sec, SAMPLE_RATE)
    rng = _rng_for(sound_id)
    raw = synth_fn(t, rng)
    mastered, peak_dbfs = _master_signal(raw, TARGET_PEAK_LINEAR)
    ogg_bytes = encode_pcm16_ogg_vorbis(mastered, SAMPLE_RATE)
    return ogg_bytes, {
        "sound_id": spec.sound_id,
        "category": spec.category,
        "event_key": spec.event_key,
        "event_name": spec.event_name,
        "resource_path": spec.resource_path,
        "zip_rel_path": spec.zip_rel_path,
        "duration_sec": spec.duration_sec,
        "sample_rate": SAMPLE_RATE,
        "peak_dbfs": peak_dbfs,
        "ogg_bytes": len(ogg_bytes),
        "ogg_magic_ok": ogg_bytes.startswith(OGG_MAGIC),
    }


def build_sounds_json(namespace: str = NAMESPACE) -> Dict[str, Any]:
    """Build a Minecraft resource pack sounds.json manifest covering all 46 custom events."""
    doc: Dict[str, Any] = {}
    for spec in SOUND_SPECS:
        doc[spec.event_key] = {
            "category": spec.mc_category,
            "subtitle": f"subtitles.{namespace}.{spec.event_key}",
            "sounds": [
                {
                    "name": f"{namespace}:{spec.category}/{spec.sound_id}",
                    "volume": spec.default_volume,
                    "pitch": spec.default_pitch,
                    "stream": False,
                }
            ],
        }
    return doc


def synthesize_sound_pack(
    out_dir: Optional[Path | str] = None,
    namespace: str = NAMESPACE,
) -> Dict[str, Any]:
    """Synthesize all 46 custom .ogg Foley sounds + assets/<ns>/sounds.json."""
    files: Dict[str, bytes] = {}
    stats: List[Dict[str, Any]] = []
    dest_root = Path(out_dir) if out_dir is not None else None

    for spec in SOUND_SPECS:
        ogg_bytes, metrics = synthesize_sound(spec.sound_id)
        zip_rel = f"assets/{namespace}/sounds/{spec.category}/{spec.sound_id}.ogg"
        files[zip_rel] = ogg_bytes
        stats.append(metrics)
        if dest_root is not None:
            fp = dest_root / zip_rel
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_bytes(ogg_bytes)

    sounds_json = build_sounds_json(namespace=namespace)
    sounds_json_bytes = (json.dumps(sounds_json, indent=2, ensure_ascii=True) + "\n").encode("utf-8")
    sounds_json_rel = f"assets/{namespace}/sounds.json"
    files[sounds_json_rel] = sounds_json_bytes
    if dest_root is not None:
        sjp = dest_root / sounds_json_rel
        sjp.parent.mkdir(parents=True, exist_ok=True)
        sjp.write_bytes(sounds_json_bytes)

    return {
        "schema_version": SCHEMA_VERSION,
        "namespace": namespace,
        "count": len(stats),
        "sounds_json_rel": sounds_json_rel,
        "sounds_json": sounds_json,
        "files": files,
        "stats": stats,
        "total_ogg_bytes": sum(item["ogg_bytes"] for item in stats),
    }


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni_sound_synth",
        description="Synthesize 46 procedural Foley .ogg sounds and sounds.json for OmniStudio.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="List all 46 sound specs.")
    p_all = sub.add_parser("synthesize-all", help="Synthesize all 46 .ogg sounds and sounds.json.")
    p_all.add_argument("--out", required=True, help="Output root directory.")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    if args.cmd == "list":
        payload = [
            {
                "sound_id": s.sound_id,
                "category": s.category,
                "event_name": s.event_name,
                "zip_rel_path": s.zip_rel_path,
                "duration_sec": s.duration_sec,
            }
            for s in SOUND_SPECS
        ]
        print(json.dumps(payload, indent=2, ensure_ascii=True))
        return 0
    if args.cmd == "synthesize-all":
        res = synthesize_sound_pack(out_dir=Path(args.out))
        summary = {k: v for k, v in res.items() if k not in ("files", "sounds_json")}
        print(json.dumps(summary, indent=2, ensure_ascii=True))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
