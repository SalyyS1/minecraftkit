#!/usr/bin/env python3
"""Minecraft server engineering toolkit: Anvil MCA, Sponge/Litematica schematics, tuning, ops provisioning, perf diagnostics, and dependency resolution."""

from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import secrets
import stat
import statistics
import struct
import sys
import time
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
import zlib

import nbtlib
from nbtlib import Byte, ByteArray, Compound, Int, IntArray, List as NbtList, Long, LongArray, Short, String
import numpy as np
import yaml

try:
    import httpx
except ModuleNotFoundError:  # only the server-jar and plugin downloads need it
    httpx = None  # type: ignore[assignment]

USER_AGENT = "MinecraftKit (https://github.com/SalyyS1/minecraftkit)"
FILL_V3_BASE = "https://fill.papermc.io/v3"
PURPUR_V2_BASE = "https://api.purpurmc.org/v2"
MODRINTH_V2_BASE = "https://api.modrinth.com/v2"
HANGAR_V1_BASE = "https://hangar.papermc.io/api/v1"
GITHUB_API_BASE = "https://api.github.com"

MAX_VOXEL_CELLS = 256_000_000

AIR_BLOCKS: frozenset[str] = frozenset(
    {
        "minecraft:air",
        "minecraft:cave_air",
        "minecraft:void_air",
    }
)

DEFAULT_MODRINTH_PLUGINS: tuple[str, ...] = (
    "LuckPerms",
    "PlaceholderAPI",
    "ViaVersion",
    "ViaBackwards",
    "FancyHolograms",
)

MODRINTH_SLUG_ALIASES: dict[str, str] = {
    "luckperms": "luckperms",
    "placeholderapi": "placeholderapi",
    "viaversion": "viaversion",
    "viabackwards": "viabackwards",
    "fancyholograms": "fancyholograms",
    "fancynpcs": "fancynpcs",
    "chunky": "chunky",
    "bluemap": "bluemap",
    "packetevents": "packetevents",
    "fastasyncworldedit": "fastasyncworldedit",
    "worldguard": "worldguard",
    "worldedit": "worldedit",
    "spark": "spark",
    "vaultunlocked": "vaultunlocked",
}

GITHUB_PLUGIN_REPOS: dict[str, str] = {
    "vault": "MilkBowl/Vault",
    "vaultunlocked": "TheNewEconomy/VaultUnlocked",
    "protocollib": "dmulloy2/ProtocolLib",
    "spark": "lucko/spark",
    "placeholderapi": "PlaceholderAPI/PlaceholderAPI",
    "viaversion": "ViaVersion/ViaVersion",
    "viabackwards": "ViaVersion/ViaBackwards",
}

LEGACY_BLOCK_ID_MAP: dict[int, str] = {
    0: "minecraft:air",
    1: "minecraft:stone",
    2: "minecraft:grass_block",
    3: "minecraft:dirt",
    4: "minecraft:cobblestone",
    5: "minecraft:oak_planks",
    7: "minecraft:bedrock",
    8: "minecraft:water",
    9: "minecraft:water",
    10: "minecraft:lava",
    11: "minecraft:lava",
    12: "minecraft:sand",
    13: "minecraft:gravel",
    14: "minecraft:gold_ore",
    15: "minecraft:iron_ore",
    16: "minecraft:coal_ore",
    17: "minecraft:oak_log",
    18: "minecraft:oak_leaves",
    20: "minecraft:glass",
    24: "minecraft:sandstone",
    49: "minecraft:obsidian",
}

MC_VERSION_RE = re.compile(r"^\d+\.\d+(?:\.\d+)?(?:-[A-Za-z0-9._-]+)?$")
MCA_FILENAME_RE = re.compile(r"^r\.(-?\d+)\.(-?\d+)\.mca$")

COMPRESSION_NAMES: dict[int, str] = {
    1: "gzip",
    2: "zlib",
    3: "uncompressed",
    4: "lz4",
}


def parse_mc_version(version_str: str) -> Tuple[int, ...]:
    cleaned = version_str.strip()
    if not MC_VERSION_RE.match(cleaned):
        raise ValueError(
            f"Invalid Minecraft version format: {version_str!r}. Expected MAJOR.MINOR or MAJOR.MINOR.PATCH (e.g. 1.21.4, 26.3)."
        )
    core = cleaned.split("-", 1)[0]
    return tuple(int(p) for p in core.split("."))


def requires_java_25(mc_version: str) -> bool:
    parsed = parse_mc_version(mc_version)
    return parsed[0] >= 26


def supports_lz4_regions(mc_version: str) -> bool:
    parsed = parse_mc_version(mc_version)
    if parsed[0] >= 26:
        return True
    padded = parsed + (0,) * max(0, 3 - len(parsed))
    return padded[:3] >= (1, 20, 5)


def supports_pause_when_empty(mc_version: str) -> bool:
    parsed = parse_mc_version(mc_version)
    if parsed[0] >= 26:
        return True
    padded = parsed + (0,) * max(0, 3 - len(parsed))
    return padded[:3] >= (1, 21, 2)


# ---------------------------------------------------------------------------
# Anvil .mca / .mcc Region Parser and Voxel Volume Extractor
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ChunkHeader:
    local_x: int
    local_z: int
    chunk_x: int
    chunk_z: int
    sector_offset: int
    sector_count: int
    timestamp: int


def decode_anvil_section_indices(data_longs: Optional[Sequence[int]], palette_len: int) -> np.ndarray:
    """Decode a 16x16x16 Anvil section block_states array in (y, z, x) order.

    Post-1.16 Anvil bit-packing does not span across 64-bit long boundaries.
    """
    if palette_len <= 0:
        raise ValueError("Section palette cannot be empty.")
    if palette_len == 1 or data_longs is None or len(data_longs) == 0:
        return np.zeros((16, 16, 16), dtype=np.int32)

    bits_per_entry = max(4, (palette_len - 1).bit_length())
    values_per_long = 64 // bits_per_entry
    expected_longs = (4096 + values_per_long - 1) // values_per_long
    if len(data_longs) < expected_longs:
        raise ValueError(
            f"Truncated section data array: got {len(data_longs)} longs, expected {expected_longs} "
            f"(palette_len={palette_len}, bits={bits_per_entry})."
        )

    raw_u64 = np.asarray(data_longs[:expected_longs], dtype=np.int64).view(np.uint64)
    shifts = np.arange(values_per_long, dtype=np.uint64) * np.uint64(bits_per_entry)
    mask = np.uint64((1 << bits_per_entry) - 1)
    unpacked = ((raw_u64[:, None] >> shifts[None, :]) & mask).reshape(-1)[:4096]
    return unpacked.astype(np.int32, copy=False).reshape((16, 16, 16))


def encode_anvil_section_indices(grid_yzx: np.ndarray, palette_len: int) -> np.ndarray:
    """Encode a 16x16x16 (y, z, x) palette index grid into 1.18+ non-spanning 64-bit signed longs."""
    if palette_len <= 1:
        return np.empty(0, dtype=np.int64)
    flat = np.asarray(grid_yzx, dtype=np.int64).reshape(4096)
    if int(flat.min()) < 0 or int(flat.max()) >= palette_len:
        raise ValueError(f"Section palette index out of range [0, {palette_len - 1}].")
    bits = max(4, (palette_len - 1).bit_length())
    vpl = 64 // bits
    num_longs = (4096 + vpl - 1) // vpl
    padded = np.zeros(num_longs * vpl, dtype=np.uint64)
    padded[:4096] = flat.astype(np.uint64, copy=False)
    mat = padded.reshape(num_longs, vpl)
    shifts = np.arange(vpl, dtype=np.uint64) * np.uint64(bits)
    words = np.bitwise_or.reduce(mat << shifts[None, :], axis=1)
    return words.view(np.int64)


def decode_anvil_section_indices_spanning(data_longs: Optional[Sequence[int]], palette_len: int) -> np.ndarray:
    """Decode a pre-1.16 (1.13-1.15) Anvil section where entries span 64-bit long boundaries."""
    if palette_len <= 0:
        raise ValueError("Section palette cannot be empty.")
    if palette_len == 1 or data_longs is None or len(data_longs) == 0:
        return np.zeros((16, 16, 16), dtype=np.int32)

    bits_per_entry = max(4, (palette_len - 1).bit_length())
    expected_longs = (4096 * bits_per_entry + 63) // 64
    if len(data_longs) < expected_longs:
        raise ValueError(
            f"Truncated pre-1.16 spanning section data array: got {len(data_longs)} longs, expected {expected_longs} "
            f"(palette_len={palette_len}, bits={bits_per_entry})."
        )

    words = np.asarray(data_longs[:expected_longs], dtype=np.int64).view(np.uint64)
    idx = np.arange(4096, dtype=np.int64)
    bit_pos = idx * bits_per_entry
    start_word = bit_pos >> 6
    end_word = (bit_pos + bits_per_entry - 1) >> 6
    start_off = (bit_pos & 63).astype(np.uint64)
    mask = np.uint64((1 << bits_per_entry) - 1)

    lo = words[start_word] >> start_off
    spanning = end_word != start_word
    vals = lo & mask
    if np.any(spanning):
        hi_shift = np.uint64(64) - start_off[spanning]
        hi = words[end_word[spanning]] << hi_shift
        vals[spanning] = (lo[spanning] | hi) & mask
    return vals.astype(np.int32, copy=False).reshape((16, 16, 16))


def format_block_state(entry: Compound, include_properties: bool = False) -> str:
    name = str(entry["Name"])
    if not include_properties:
        return name
    props = entry.get("Properties")
    if not props:
        return name
    pairs = ",".join(f"{k}={props[k]}" for k in sorted(props.keys()))
    return f"{name}[{pairs}]"


_XXH32_PRIME1 = 0x9E3779B1
_XXH32_PRIME2 = 0x85EBCA77
_XXH32_PRIME3 = 0xC2B2AE3D
_XXH32_PRIME4 = 0x27D4EB2F
_XXH32_PRIME5 = 0x165667B1
_XXH32_MASK = 0xFFFFFFFF
_LZ4_JAVA_DEFAULT_SEED = 0x9747B28C
_LZ4_JAVA_BLOCK_SIZE = 65536


def _rotl32(val: int, bits: int) -> int:
    return ((val << bits) | (val >> (32 - bits))) & _XXH32_MASK


def xxhash32(data: bytes, seed: int = _LZ4_JAVA_DEFAULT_SEED) -> int:
    """Compute 32-bit xxHash matching net.jpountz.xxhash.StreamingXXHash32."""
    try:
        import xxhash  # type: ignore[import-not-found]

        return int(xxhash.xxh32_intdigest(data, seed=seed))
    except ImportError:
        pass

    n = len(data)
    p = 0
    seed_u = seed & _XXH32_MASK
    if n >= 16:
        v1 = (seed_u + _XXH32_PRIME1 + _XXH32_PRIME2) & _XXH32_MASK
        v2 = (seed_u + _XXH32_PRIME2) & _XXH32_MASK
        v3 = seed_u
        v4 = (seed_u - _XXH32_PRIME1) & _XXH32_MASK
        limit = n - 16
        while p <= limit:
            k1, k2, k3, k4 = struct.unpack_from("<IIII", data, p)
            v1 = (_rotl32((v1 + k1 * _XXH32_PRIME2) & _XXH32_MASK, 13) * _XXH32_PRIME1) & _XXH32_MASK
            v2 = (_rotl32((v2 + k2 * _XXH32_PRIME2) & _XXH32_MASK, 13) * _XXH32_PRIME1) & _XXH32_MASK
            v3 = (_rotl32((v3 + k3 * _XXH32_PRIME2) & _XXH32_MASK, 13) * _XXH32_PRIME1) & _XXH32_MASK
            v4 = (_rotl32((v4 + k4 * _XXH32_PRIME2) & _XXH32_MASK, 13) * _XXH32_PRIME1) & _XXH32_MASK
            p += 16
        h32 = (_rotl32(v1, 1) + _rotl32(v2, 7) + _rotl32(v3, 12) + _rotl32(v4, 18)) & _XXH32_MASK
    else:
        h32 = (seed_u + _XXH32_PRIME5) & _XXH32_MASK

    h32 = (h32 + n) & _XXH32_MASK
    while p + 4 <= n:
        k1 = struct.unpack_from("<I", data, p)[0]
        h32 = (_rotl32((h32 + k1 * _XXH32_PRIME3) & _XXH32_MASK, 17) * _XXH32_PRIME4) & _XXH32_MASK
        p += 4
    while p < n:
        h32 = (_rotl32((h32 + data[p] * _XXH32_PRIME5) & _XXH32_MASK, 11) * _XXH32_PRIME1) & _XXH32_MASK
        p += 1

    h32 ^= h32 >> 15
    h32 = (h32 * _XXH32_PRIME2) & _XXH32_MASK
    h32 ^= h32 >> 13
    h32 = (h32 * _XXH32_PRIME3) & _XXH32_MASK
    h32 ^= h32 >> 16
    return h32


def _compress_java_lz4_block_stream(raw: bytes) -> bytes:
    """Compress raw bytes into Minecraft 1.20.5+ net.jpountz.lz4.LZ4BlockOutputStream frames."""
    try:
        import lz4.block  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "LZ4 chunk compression (type 4) requires python 'lz4' package."
        ) from exc

    # StreamingXXHash32.asChecksum().getValue() masks xxHash32 to 28 bits; level nibble 6 = 64 KiB blocks.
    out = bytearray()
    total = len(raw)
    pos = 0
    while pos < total:
        block = raw[pos : pos + _LZ4_JAVA_BLOCK_SIZE]
        pos += len(block)
        checksum_28 = xxhash32(block, _LZ4_JAVA_DEFAULT_SEED) & 0x0FFFFFFF
        compressed = lz4.block.compress(block, store_size=False)
        if len(compressed) < len(block):
            token = 0x26
            payload = compressed
        else:
            token = 0x16
            payload = block
        out.extend(struct.pack("<8sBIII", b"LZ4Block", token, len(payload), len(block), checksum_28))
        out.extend(payload)
    # Mandatory empty EOF block required by LZ4BlockInputStream(stopOnEmptyBlock=true).
    out.extend(struct.pack("<8sBIII", b"LZ4Block", 0x16, 0, 0, 0))
    return bytes(out)


def _compress_anvil_stream(raw_nbt: bytes, comp_type: int) -> bytes:
    if comp_type == 1:
        return gzip.compress(raw_nbt)
    if comp_type == 2:
        return zlib.compress(raw_nbt, level=6)
    if comp_type == 3:
        return raw_nbt
    if comp_type == 4:
        return _compress_java_lz4_block_stream(raw_nbt)
    raise ValueError(f"Unsupported Anvil chunk compression type: {comp_type}")


def _decompress_anvil_stream(
    compression_byte: int,
    payload: bytes,
    region_dir: Path,
    chunk_x: int,
    chunk_z: int,
    verify_lz4_checksum: bool = False,
) -> Tuple[bytes, int, bool]:
    is_external = (compression_byte & 0x80) != 0
    base_type = compression_byte & 0x7F
    if is_external:
        ext_path = region_dir / f"c.{chunk_x}.{chunk_z}.mcc"
        if not ext_path.is_file():
            raise FileNotFoundError(f"Missing external chunk spillover file: {ext_path}")
        payload = ext_path.read_bytes()

    if base_type == 1:
        return gzip.decompress(payload), base_type, is_external
    if base_type == 2:
        return zlib.decompress(payload), base_type, is_external
    if base_type == 3:
        return payload, base_type, is_external
    if base_type == 4:
        try:
            import lz4.block  # type: ignore[import-not-found]
            import lz4.frame  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "Chunk uses LZ4 compression (type 4) but python 'lz4' package is not installed."
            ) from exc
        # Minecraft LZ4 region streams use LZ4BlockInputStream frames ("LZ4Block" magic).
        if payload.startswith(b"\x04\x22\x4d\x18"):
            return lz4.frame.decompress(payload), base_type, is_external
        return (
            _decompress_java_lz4_block_stream(payload, lz4.block, verify_checksum=verify_lz4_checksum),
            base_type,
            is_external,
        )

    raise ValueError(f"Unsupported Anvil chunk compression type: {compression_byte}")


def _decompress_java_lz4_block_stream(
    payload: bytes,
    lz4_block_mod: Any,
    verify_checksum: bool = False,
) -> bytes:
    """Decompress net.jpountz.lz4.LZ4BlockInputStream frames used by Minecraft 1.20.5+."""
    out = bytearray()
    pos = 0
    total = len(payload)
    while pos < total:
        if pos + 21 > total or payload[pos : pos + 8] != b"LZ4Block":
            raise ValueError("Invalid LZ4Block stream header in chunk payload.")
        token = payload[pos + 8]
        method = token & 0xF0
        comp_len, decomp_len, checksum = struct.unpack_from("<III", payload, pos + 9)
        pos += 21
        if comp_len == 0 and decomp_len == 0:
            break
        if pos + comp_len > total:
            raise ValueError(
                f"Truncated LZ4Block frame: expected {comp_len} compressed bytes, only {total - pos} remaining."
            )
        block = payload[pos : pos + comp_len]
        pos += comp_len
        if method == 0x10:
            if len(block) != decomp_len:
                raise ValueError("Uncompressed LZ4Block length mismatch.")
            decomp = block
        elif method == 0x20:
            decomp = lz4_block_mod.decompress(block, uncompressed_size=decomp_len)
        else:
            raise ValueError(f"Unsupported LZ4Block compression method token: 0x{token:02x}")
        if verify_checksum:
            actual_ck = xxhash32(decomp, _LZ4_JAVA_DEFAULT_SEED) & 0x0FFFFFFF
            if actual_ck != checksum:
                raise ValueError(
                    f"LZ4Block checksum mismatch: expected 0x{checksum:07x}, computed 0x{actual_ck:07x}."
                )
        out.extend(decomp)
    return bytes(out)


class RegionFile:
    """Parser for a single Anvil r.<rx>.<rz>.mca file."""

    def __init__(self, path: Path, region_coords: Optional[Tuple[int, int]] = None) -> None:
        self.path = path
        if region_coords is not None:
            self.region_x, self.region_z = int(region_coords[0]), int(region_coords[1])
        else:
            match = MCA_FILENAME_RE.match(path.name)
            if not match:
                raise ValueError(f"Filename does not match r.<rx>.<rz>.mca: {path.name}")
            self.region_x = int(match.group(1))
            self.region_z = int(match.group(2))
        self._fp = path.open("rb")
        self._file_size = path.stat().st_size
        self._headers: List[ChunkHeader] = []
        self.corrupted_reason: Optional[str] = None
        if self._file_size == 0:
            self.corrupted_reason = f"Region file {path.name} is empty (0 bytes; expected >= 8192-byte Anvil header)."
        elif self._file_size < 8192:
            self.corrupted_reason = (
                f"Region file {path.name} is truncated ({self._file_size} bytes; expected >= 8192-byte Anvil header)."
            )
        else:
            self._parse_header()

    def __enter__(self) -> "RegionFile":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def close(self) -> None:
        if not self._fp.closed:
            self._fp.close()

    def _parse_header(self) -> None:
        self._fp.seek(0)
        header = self._fp.read(8192)
        if len(header) < 8192:
            return
        for slot in range(1024):
            off = slot * 4
            b0, b1, b2, sector_count = header[off : off + 4]
            sector_offset = (b0 << 16) | (b1 << 8) | b2
            if sector_offset < 2 or sector_count == 0:
                continue
            timestamp = struct.unpack_from(">I", header, 4096 + off)[0]
            local_x = slot & 31
            local_z = slot >> 5
            chunk_x = (self.region_x << 5) + local_x
            chunk_z = (self.region_z << 5) + local_z
            self._headers.append(
                ChunkHeader(
                    local_x=local_x,
                    local_z=local_z,
                    chunk_x=chunk_x,
                    chunk_z=chunk_z,
                    sector_offset=sector_offset,
                    sector_count=sector_count,
                    timestamp=timestamp,
                )
            )

    @property
    def chunks(self) -> List[ChunkHeader]:
        return self._headers

    def read_chunk(self, hdr: ChunkHeader, verify_lz4_checksum: bool = False) -> Tuple[nbtlib.File, int, bool]:
        byte_pos = hdr.sector_offset * 4096
        if byte_pos + 5 > self._file_size:
            raise ValueError(
                f"Chunk ({hdr.chunk_x}, {hdr.chunk_z}) sector offset {hdr.sector_offset} exceeds file size."
            )
        self._fp.seek(byte_pos)
        prefix = self._fp.read(5)
        byte_length = struct.unpack(">I", prefix[:4])[0]
        compression_byte = prefix[4]
        if byte_length < 1:
            raise ValueError(f"Chunk ({hdr.chunk_x}, {hdr.chunk_z}) has invalid length {byte_length}.")
        payload_len = byte_length - 1
        payload = self._fp.read(payload_len)
        if len(payload) < payload_len:
            raise ValueError(
                f"Truncated payload for chunk ({hdr.chunk_x}, {hdr.chunk_z}): "
                f"expected {payload_len} bytes, got {len(payload)}."
            )
        raw_nbt, base_type, is_external = _decompress_anvil_stream(
            compression_byte,
            payload,
            self.path.parent,
            hdr.chunk_x,
            hdr.chunk_z,
            verify_lz4_checksum=verify_lz4_checksum,
        )
        nbt_file = nbtlib.File.parse(io.BytesIO(raw_nbt))
        return nbt_file, base_type, is_external


def _resolve_region_files(
    target: Path,
    min_chunk_x: Optional[int] = None,
    max_chunk_x: Optional[int] = None,
    min_chunk_z: Optional[int] = None,
    max_chunk_z: Optional[int] = None,
) -> List[Path]:
    if target.is_file():
        return [target]
    if not target.is_dir():
        raise FileNotFoundError(f"Region path does not exist: {target}")

    # Allow passing a world folder directly if it contains a region/ child.
    search_dir = target / "region" if (target / "region").is_dir() and not any(target.glob("r.*.*.mca")) else target

    candidates: List[Path] = []
    min_rx = min_chunk_x >> 5 if min_chunk_x is not None else None
    max_rx = max_chunk_x >> 5 if max_chunk_x is not None else None
    min_rz = min_chunk_z >> 5 if min_chunk_z is not None else None
    max_rz = max_chunk_z >> 5 if max_chunk_z is not None else None

    for child in sorted(search_dir.iterdir()):
        if not child.is_file():
            continue
        match = MCA_FILENAME_RE.match(child.name)
        if not match:
            continue
        rx = int(match.group(1))
        rz = int(match.group(2))
        if min_rx is not None and rx < min_rx:
            continue
        if max_rx is not None and rx > max_rx:
            continue
        if min_rz is not None and rz < min_rz:
            continue
        if max_rz is not None and rz > max_rz:
            continue
        candidates.append(child)
    return candidates


def _chunk_root_compound(nbt_file: nbtlib.File) -> Compound:
    if "sections" in nbt_file:
        return nbt_file
    if "Level" in nbt_file and isinstance(nbt_file["Level"], Compound):
        return nbt_file["Level"]
    if "Status" in nbt_file or "xPos" in nbt_file:
        return nbt_file
    return nbt_file


def _decode_anvil_section(
    section: Compound,
    data_version: Optional[int],
    include_properties: bool,
) -> Optional[Tuple[int, List[str], Optional[np.ndarray]]]:
    """Decode a single Anvil section supporting 1.18+, 1.13-1.17, and pre-1.13 formats.

    Returns (section_y, palette_names, local_grid_yzx_or_none_if_uniform) or None if empty.
    """
    if "Y" not in section:
        raise ValueError("Anvil section missing required 'Y' coordinate tag.")
    sec_y = int(section["Y"])

    # 1.18+ format: block_states -> {palette, data}
    if "block_states" in section:
        block_states = section["block_states"]
        if not isinstance(block_states, Compound):
            raise ValueError(f"Section Y={sec_y} 'block_states' is not an NBT Compound.")
        sec_palette_tag = block_states.get("palette")
        if not sec_palette_tag:
            return None
        sec_names = [format_block_state(entry, include_properties) for entry in sec_palette_tag]
        if len(sec_names) == 1:
            return sec_y, sec_names, None
        sec_data = block_states.get("data")
        local_grid = decode_anvil_section_indices(sec_data, len(sec_names))
        return sec_y, sec_names, local_grid

    # 1.13-1.17 format: Level.Sections -> {Palette, BlockStates}
    if "Palette" in section:
        sec_palette_tag = section["Palette"]
        if not sec_palette_tag:
            return None
        sec_names = [format_block_state(entry, include_properties) for entry in sec_palette_tag]
        if len(sec_names) == 1:
            return sec_y, sec_names, None
        sec_data = section.get("BlockStates")
        if sec_data is None or len(sec_data) == 0:
            return sec_y, sec_names, np.zeros((16, 16, 16), dtype=np.int32)
        bits = max(4, (len(sec_names) - 1).bit_length())
        non_spanning_len = (4096 + (64 // bits) - 1) // (64 // bits)
        spanning_len = (4096 * bits + 63) // 64
        use_spanning = False
        if data_version is not None and data_version < 2529:
            use_spanning = True
        elif len(sec_data) == spanning_len and len(sec_data) != non_spanning_len:
            use_spanning = True
        if use_spanning:
            local_grid = decode_anvil_section_indices_spanning(sec_data, len(sec_names))
        else:
            local_grid = decode_anvil_section_indices(sec_data, len(sec_names))
        return sec_y, sec_names, local_grid

    # Pre-1.13 legacy format: Level.Sections -> {Blocks (4096 bytes)}
    if "Blocks" in section:
        raw_blocks = section["Blocks"]
        if len(raw_blocks) < 4096:
            raise ValueError(f"Truncated legacy Blocks array in section Y={sec_y}: got {len(raw_blocks)} bytes.")
        arr = (np.asarray(raw_blocks[:4096], dtype=np.int16) & 0xFF).reshape((16, 16, 16))
        unique_ids, inv = np.unique(arr, return_inverse=True)
        sec_names = [LEGACY_BLOCK_ID_MAP.get(int(bid), f"minecraft:legacy_id_{int(bid)}") for bid in unique_ids.tolist()]
        if len(sec_names) == 1:
            return sec_y, sec_names, None
        return sec_y, sec_names, inv.astype(np.int32, copy=False).reshape((16, 16, 16))

    return None


def extract_voxel_volume(
    region_path: str | Path,
    center: Tuple[int, int] = (0, 0),
    radius: int = 32,
    y_min: int = -64,
    y_max: int = 319,
    include_properties: bool = False,
    out_path: Optional[str | Path] = None,
) -> Dict[str, Any]:
    """Extract a 3D block voxel array in (X, Y, Z) axis order from Anvil .mca files.

    Designed for direct Python import by downstream 3D renderers and showcase pipelines.
    Index 0 in the returned palette is always 'minecraft:air'.
    """
    t0 = time.perf_counter()
    target = Path(region_path)
    cx_center, cz_center = int(center[0]), int(center[1])
    rad = int(radius)
    if rad < 0:
        raise ValueError(f"radius must be >= 0, got {rad}.")

    min_x = cx_center - rad
    max_x = cx_center + rad
    min_z = cz_center - rad
    max_z = cz_center + rad
    min_y = int(y_min)
    max_y = int(y_max)
    if max_y < min_y:
        raise ValueError(f"y_max ({max_y}) must be >= y_min ({min_y}).")

    size_x = max_x - min_x + 1
    size_y = max_y - min_y + 1
    size_z = max_z - min_z + 1
    total_cells = size_x * size_y * size_z
    if total_cells > MAX_VOXEL_CELLS:
        raise ValueError(
            f"Requested voxel volume {size_x}x{size_y}x{size_z} ({total_cells:,} cells) exceeds safety limit "
            f"of {MAX_VOXEL_CELLS:,} cells. Reduce --radius or narrow --y-min/--y-max."
        )

    min_chunk_x = min_x >> 4
    max_chunk_x = max_x >> 4
    min_chunk_z = min_z >> 4
    max_chunk_z = max_z >> 4

    region_files = _resolve_region_files(target, min_chunk_x, max_chunk_x, min_chunk_z, max_chunk_z)

    voxels = np.zeros((size_x, size_y, size_z), dtype=np.int32)
    palette: List[str] = ["minecraft:air"]
    palette_map: Dict[str, int] = {"minecraft:air": 0}
    air_ids: set[int] = {0}

    def get_palette_id(block_name: str) -> int:
        existing = palette_map.get(block_name)
        if existing is not None:
            return existing
        pid = len(palette)
        palette.append(block_name)
        palette_map[block_name] = pid
        base_name = block_name.split("[", 1)[0]
        if base_name in AIR_BLOCKS:
            air_ids.add(pid)
        return pid

    chunks_inspected = 0
    sections_inspected = 0
    corrupted_region_files = 0
    data_versions: Counter[str] = Counter()
    compression_types: Counter[str] = Counter()
    block_entity_counts: Counter[str] = Counter()
    corrupted_chunks: List[Dict[str, Any]] = []

    for mca_path in region_files:
        with RegionFile(mca_path) as rf:
            if rf.corrupted_reason is not None:
                corrupted_region_files += 1
                corrupted_chunks.append(
                    {
                        "file": mca_path.name,
                        "chunk": None,
                        "error": rf.corrupted_reason,
                    }
                )
                continue

            for hdr in rf.chunks:
                if (
                    hdr.chunk_x < min_chunk_x
                    or hdr.chunk_x > max_chunk_x
                    or hdr.chunk_z < min_chunk_z
                    or hdr.chunk_z > max_chunk_z
                ):
                    continue
                try:
                    nbt_file, base_type, is_external = rf.read_chunk(hdr)
                    root = _chunk_root_compound(nbt_file)
                    dv_raw = nbt_file.get("DataVersion", root.get("DataVersion"))
                    dv_int = int(dv_raw) if dv_raw is not None else None
                except Exception as exc:
                    corrupted_chunks.append(
                        {
                            "file": mca_path.name,
                            "chunk": [hdr.chunk_x, hdr.chunk_z],
                            "error": str(exc),
                        }
                    )
                    continue

                chunks_inspected += 1
                comp_label = COMPRESSION_NAMES.get(base_type, f"type_{base_type}")
                if is_external:
                    comp_label = f"{comp_label}+external"
                compression_types[comp_label] += 1

                if dv_int is not None:
                    data_versions[str(dv_int)] += 1

                block_entities = root.get("block_entities")
                if block_entities is None:
                    block_entities = root.get("TileEntities", ())
                for be in block_entities or ():
                    if isinstance(be, Compound) and "id" in be:
                        try:
                            bx = int(be.get("x", 0))
                            by = int(be.get("y", 0))
                            bz = int(be.get("z", 0))
                        except (TypeError, ValueError):
                            continue
                        if min_x <= bx <= max_x and min_y <= by <= max_y and min_z <= bz <= max_z:
                            block_entity_counts[str(be["id"])] += 1

                chunk_base_x = hdr.chunk_x << 4
                chunk_base_z = hdr.chunk_z << 4
                lx0 = max(0, min_x - chunk_base_x)
                lx1 = min(15, max_x - chunk_base_x)
                lz0 = max(0, min_z - chunk_base_z)
                lz1 = min(15, max_z - chunk_base_z)
                if lx0 > lx1 or lz0 > lz1:
                    continue

                vx0 = (chunk_base_x + lx0) - min_x
                vx1 = (chunk_base_x + lx1) - min_x + 1
                vz0 = (chunk_base_z + lz0) - min_z
                vz1 = (chunk_base_z + lz1) - min_z + 1

                sections_list = root.get("sections")
                if sections_list is None:
                    sections_list = root.get("Sections", ())
                if not isinstance(sections_list, (list, tuple, NbtList)):
                    corrupted_chunks.append(
                        {
                            "file": mca_path.name,
                            "chunk": [hdr.chunk_x, hdr.chunk_z],
                            "error": "Chunk sections tag is not an NBT List.",
                        }
                    )
                    continue

                for sec_idx, section in enumerate(sections_list):
                    try:
                        if not isinstance(section, Compound):
                            raise ValueError(f"Section index {sec_idx} is not an NBT Compound.")
                        decoded_sec = _decode_anvil_section(section, dv_int, include_properties)
                        if decoded_sec is None:
                            continue
                        sec_y, sec_names, local_grid = decoded_sec
                        sec_base_y = sec_y << 4
                        ly0 = max(0, min_y - sec_base_y)
                        ly1 = min(15, max_y - sec_base_y)
                        if ly0 > ly1:
                            continue

                        sections_inspected += 1
                        vy0 = (sec_base_y + ly0) - min_y
                        vy1 = (sec_base_y + ly1) - min_y + 1

                        if local_grid is None:
                            base_single = sec_names[0].split("[", 1)[0]
                            if base_single in AIR_BLOCKS:
                                continue
                            pid = get_palette_id(sec_names[0])
                            voxels[vx0:vx1, vy0:vy1, vz0:vz1] = pid
                            continue

                        lut = np.array([get_palette_id(name) for name in sec_names], dtype=np.int32)
                        # Guard against out-of-range palette indices in malformed chunks.
                        np.clip(local_grid, 0, len(lut) - 1, out=local_grid)
                        mapped = lut[local_grid[ly0 : ly1 + 1, lz0 : lz1 + 1, lx0 : lx1 + 1]]
                        # Transpose (Y, Z, X) -> (X, Y, Z).
                        voxels[vx0:vx1, vy0:vy1, vz0:vz1] = np.transpose(mapped, (2, 0, 1))
                    except Exception as exc:
                        sec_y_val = None
                        if isinstance(section, Compound) and "Y" in section:
                            try:
                                sec_y_val = int(section["Y"])
                            except (TypeError, ValueError):
                                sec_y_val = None
                        corrupted_chunks.append(
                            {
                                "file": mca_path.name,
                                "chunk": [hdr.chunk_x, hdr.chunk_z],
                                "section_y": sec_y_val,
                                "error": str(exc),
                            }
                        )
                        continue

    air_id_array = np.array(sorted(air_ids), dtype=np.int32)
    non_air_mask = ~np.isin(voxels, air_id_array)

    unique_ids, counts = np.unique(voxels, return_counts=True)
    palette_frequency: Dict[str, int] = {}
    total_air_blocks = 0
    total_non_air_blocks = 0
    for pid_val, cnt_val in zip(unique_ids.tolist(), counts.tolist()):
        if pid_val in air_ids:
            total_air_blocks += cnt_val
        else:
            palette_frequency[palette[pid_val]] = cnt_val
            total_non_air_blocks += cnt_val

    palette_frequency = dict(sorted(palette_frequency.items(), key=lambda kv: (-kv[1], kv[0])))

    bounds: Optional[Dict[str, List[int]]] = None
    heightmap: Dict[str, Dict[str, Any]] = {}
    if total_non_air_blocks > 0:
        nz_x, nz_y, nz_z = np.nonzero(non_air_mask)
        bounds = {
            "min": [int(nz_x.min()) + min_x, int(nz_y.min()) + min_y, int(nz_z.min()) + min_z],
            "max": [int(nz_x.max()) + min_x, int(nz_y.max()) + min_y, int(nz_z.max()) + min_z],
        }
        has_surface = non_air_mask.any(axis=1)
        rev_argmax = np.argmax(non_air_mask[:, ::-1, :], axis=1)
        top_y_idx = (size_y - 1) - rev_argmax
        xs, zs = np.nonzero(has_surface)
        for xi, zi in zip(xs.tolist(), zs.tolist()):
            yi = int(top_y_idx[xi, zi])
            wx = xi + min_x
            wy = yi + min_y
            wz = zi + min_z
            top_block = palette[int(voxels[xi, yi, zi])]
            heightmap[f"{wx},{wz}"] = {"y": wy, "block": top_block}

    elapsed = round(time.perf_counter() - t0, 4)

    result: Dict[str, Any] = {
        "source": str(target),
        "origin": [min_x, min_y, min_z],
        "shape": [size_x, size_y, size_z],
        "axes": "xyz",
        "query_bounds": {
            "center": [cx_center, cz_center],
            "radius": rad,
            "min": [min_x, min_y, min_z],
            "max": [max_x, max_y, max_z],
        },
        "bounds": bounds,
        "palette": palette,
        "palette_frequency": palette_frequency,
        "heightmap": heightmap,
        "voxels": voxels,
        "stats": {
            "region_files_scanned": len(region_files),
            "corrupted_region_files": corrupted_region_files,
            "chunks_inspected": chunks_inspected,
            "sections_inspected": sections_inspected,
            "unique_non_air_blocks": len(palette_frequency),
            "total_non_air_blocks": total_non_air_blocks,
            "total_air_blocks": total_air_blocks,
            "heightmap_columns": len(heightmap),
            "data_versions": dict(data_versions),
            "compression_types": dict(compression_types),
            "block_entity_counts": dict(block_entity_counts.most_common()),
            "corrupted_chunks": corrupted_chunks,
            "corrupted_count": len(corrupted_chunks),
            "elapsed_seconds": elapsed,
        },
    }

    if out_path is not None:
        save_voxel_volume(result, Path(out_path))

    return result


def save_voxel_volume(volume: Dict[str, Any], out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    suffix = out_path.suffix.lower()
    voxels: np.ndarray = volume["voxels"]
    palette: List[str] = volume["palette"]
    origin: List[int] = volume["origin"]

    if suffix == ".npz":
        compact_dtype = np.uint16 if len(palette) <= 65535 else np.int32
        np.savez_compressed(
            out_path,
            voxels=voxels.astype(compact_dtype, copy=False),
            palette=np.array(palette, dtype=str),
            origin=np.array(origin, dtype=np.int32),
            shape=np.array(volume["shape"], dtype=np.int32),
        )
        return out_path

    if suffix == ".json":
        air_ids = {i for i, name in enumerate(palette) if name.split("[", 1)[0] in AIR_BLOCKS}
        air_arr = np.array(sorted(air_ids), dtype=np.int32)
        mask = ~np.isin(voxels, air_arr)
        xs, ys, zs = np.nonzero(mask)
        min_x, min_y, min_z = origin
        sparse_blocks = [
            [int(x) + min_x, int(y) + min_y, int(z) + min_z, int(voxels[x, y, z])]
            for x, y, z in zip(xs.tolist(), ys.tolist(), zs.tolist())
        ]
        payload = {
            "origin": origin,
            "shape": volume["shape"],
            "axes": volume["axes"],
            "bounds": volume["bounds"],
            "palette": palette,
            "non_air_count": len(sparse_blocks),
            "blocks": sparse_blocks,
        }
        out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return out_path

    raise ValueError(f"Unsupported voxel export extension '{suffix}'; expected .npz or .json.")


def inspect_mca(
    region_path: str | Path,
    center: Tuple[int, int] = (0, 0),
    radius: int = 32,
    y_min: int = -64,
    y_max: int = 319,
    include_properties: bool = False,
    top_blocks: int = 50,
    voxel_out: Optional[str | Path] = None,
    include_heightmap: bool = True,
) -> Dict[str, Any]:
    """Inspect Anvil .mca files and return a JSON-serializable audit dictionary."""
    volume = extract_voxel_volume(
        region_path=region_path,
        center=center,
        radius=radius,
        y_min=y_min,
        y_max=y_max,
        include_properties=include_properties,
        out_path=voxel_out,
    )
    freq: Dict[str, int] = volume["palette_frequency"]
    top_freq = dict(list(freq.items())[: max(1, top_blocks)])
    heightmap: Dict[str, Dict[str, Any]] = volume["heightmap"]
    ys = [entry["y"] for entry in heightmap.values()]
    heightmap_summary = (
        {
            "columns": len(ys),
            "min_y": min(ys),
            "max_y": max(ys),
            "mean_y": round(sum(ys) / len(ys), 2),
        }
        if ys
        else {"columns": 0, "min_y": None, "max_y": None, "mean_y": None}
    )

    report: Dict[str, Any] = {
        "source": volume["source"],
        "query_bounds": volume["query_bounds"],
        "bounding_box": volume["bounds"],
        "stats": volume["stats"],
        "heightmap_summary": heightmap_summary,
        "top_palette_frequency": top_freq,
        "palette_frequency": freq,
    }
    if include_heightmap:
        report["heightmap"] = heightmap
    if voxel_out is not None:
        report["voxel_export"] = str(Path(voxel_out))
    return report


def _make_anvil_palette_entry(state_str: str) -> Compound:
    base_name, props = _parse_blockstate_str(state_str.strip())
    entry = Compound({"Name": String(base_name)})
    if props:
        entry["Properties"] = Compound({k: String(v) for k, v in sorted(props.items())})
    return entry


def _mutate_118_chunk_sections(
    root: Compound,
    chunk_x: int,
    chunk_z: int,
    replace_rules: Dict[str, str],
    box_bounds: Optional[Tuple[int, int, int, int, int, int]],
    fill_block: Optional[str],
    set_points: Sequence[Tuple[int, int, int, str]],
    eff_y_min: int,
    eff_y_max: int,
) -> int:
    """Apply replace, box-fill, and single-block edits to 1.18+ Anvil sections in-place."""
    if "sections" not in root:
        if "Sections" in root:
            raise ValueError(
                f"Chunk ({chunk_x}, {chunk_z}) uses pre-1.18 'Sections' layout; patch-mca requires 1.18+ 'sections'."
            )
        root["sections"] = NbtList[Compound]()
    sections = root["sections"]
    if not isinstance(sections, (list, NbtList)):
        raise ValueError(f"Chunk ({chunk_x}, {chunk_z}) has malformed 'sections' tag.")

    chunk_base_x = chunk_x << 4
    chunk_base_z = chunk_z << 4

    if box_bounds is not None:
        bx0, by0, bz0, bx1, by1, bz1 = box_bounds
        blx0 = max(0, bx0 - chunk_base_x)
        blx1 = min(15, bx1 - chunk_base_x)
        blz0 = max(0, bz0 - chunk_base_z)
        blz1 = min(15, bz1 - chunk_base_z)
        box_xz_overlap = blx0 <= blx1 and blz0 <= blz1
    else:
        by0, by1 = eff_y_min, eff_y_max
        blx0, blx1, blz0, blz1 = 0, 15, 0, 15
        box_xz_overlap = True

    points_by_sec_y: Dict[int, List[Tuple[int, int, int, str]]] = {}
    for wx, wy, wz, state_str in set_points:
        points_by_sec_y.setdefault(wy >> 4, []).append((wx - chunk_base_x, wy & 15, wz - chunk_base_z, state_str))

    sections_by_y: Dict[int, Compound] = {}
    for sec in sections:
        if isinstance(sec, Compound) and "Y" in sec:
            sections_by_y[int(sec["Y"])] = sec

    # Create missing 1.18+ sections if --fill or --set targets them.
    needed_sec_ys: set[int] = set(points_by_sec_y.keys())
    if fill_block is not None and box_bounds is not None and box_xz_overlap:
        for sy in range(by0 >> 4, (by1 >> 4) + 1):
            needed_sec_ys.add(sy)
    for sy in sorted(needed_sec_ys):
        if sy not in sections_by_y:
            new_sec = Compound(
                {
                    "Y": Byte(sy),
                    "block_states": Compound(
                        {"palette": NbtList[Compound]([Compound({"Name": String("minecraft:air")})])}
                    ),
                }
            )
            sections.append(new_sec)
            sections_by_y[sy] = new_sec

    # Pre-split replace rules into exact-state rules (containing '[') and base-name rules.
    exact_replace: Dict[str, str] = {}
    base_replace: Dict[str, str] = {}
    for old_k, new_v in replace_rules.items():
        clean_old = old_k.strip()
        if "[" in clean_old:
            canon_old = format_block_state(_make_anvil_palette_entry(clean_old), include_properties=True)
            exact_replace[canon_old] = new_v
        else:
            base_replace[clean_old] = new_v

    block_entities = root.get("block_entities")
    be_by_sec_y: Dict[int, List[Tuple[int, int, int, int]]] = {}
    if isinstance(block_entities, (list, NbtList)) and len(block_entities) > 0:
        for be_idx, be in enumerate(block_entities):
            if isinstance(be, Compound) and "x" in be and "y" in be and "z" in be:
                bx, by, bz = int(be["x"]), int(be["y"]), int(be["z"])
                lx = bx - chunk_base_x
                lz = bz - chunk_base_z
                if 0 <= lx < 16 and 0 <= lz < 16:
                    be_by_sec_y.setdefault(by >> 4, []).append((be_idx, lx, by & 15, lz))
    orphaned_be_indices: set[int] = set()

    total_modified = 0
    for sec_y in sorted(sections_by_y.keys()):
        sec = sections_by_y[sec_y]
        sec_base_y = sec_y << 4
        sec_points = points_by_sec_y.get(sec_y, [])

        rep_ly0 = max(0, eff_y_min - sec_base_y)
        rep_ly1 = min(15, eff_y_max - sec_base_y)
        do_replace = bool(replace_rules) and box_xz_overlap and rep_ly0 <= rep_ly1

        fill_ly0 = max(0, by0 - sec_base_y)
        fill_ly1 = min(15, by1 - sec_base_y)
        do_fill = fill_block is not None and box_bounds is not None and box_xz_overlap and fill_ly0 <= fill_ly1

        if not do_replace and not do_fill and not sec_points:
            continue

        block_states = sec.get("block_states")
        if not isinstance(block_states, Compound):
            if not do_fill and not sec_points:
                continue
            block_states = Compound(
                {"palette": NbtList[Compound]([Compound({"Name": String("minecraft:air")})])}
            )
            sec["block_states"] = block_states

        palette_tag = block_states.get("palette")
        if not palette_tag:
            continue
        palette_entries: List[Compound] = list(palette_tag)
        full_names: List[str] = [format_block_state(e, include_properties=True) for e in palette_entries]
        base_names: List[str] = [str(e["Name"]) for e in palette_entries]

        # Quick skip if only --replace is active and none of the target blocks exist in this section's palette.
        replace_targets: Dict[int, str] = {}
        if do_replace:
            for pid, (fname, bname) in enumerate(zip(full_names, base_names)):
                if fname in exact_replace:
                    replace_targets[pid] = exact_replace[fname]
                elif bname in base_replace:
                    replace_targets[pid] = base_replace[bname]

        if not replace_targets and not do_fill and not sec_points:
            continue

        if len(palette_entries) == 1:
            grid = np.zeros((16, 16, 16), dtype=np.int32)
        else:
            grid = decode_anvil_section_indices(block_states.get("data"), len(palette_entries))

        state_to_pid: Dict[str, int] = {}
        for idx_p, fname in enumerate(full_names):
            state_to_pid.setdefault(fname, idx_p)

        def _ensure_pid(state_str: str) -> int:
            entry_cmp = _make_anvil_palette_entry(state_str)
            canonical = format_block_state(entry_cmp, include_properties=True)
            existing = state_to_pid.get(canonical)
            if existing is not None:
                return existing
            new_id = len(palette_entries)
            palette_entries.append(entry_cmp)
            full_names.append(canonical)
            base_names.append(str(entry_cmp["Name"]))
            state_to_pid[canonical] = new_id
            return new_id

        sec_be_orig_names: List[Tuple[int, int, int, int, str]] = []
        for be_idx, blx, bly, blz in be_by_sec_y.get(sec_y, ()):
            sec_be_orig_names.append((be_idx, blx, bly, blz, base_names[int(grid[bly, blz, blx])]))

        sec_changed = 0
        if replace_targets:
            sub = grid[rep_ly0 : rep_ly1 + 1, blz0 : blz1 + 1, blx0 : blx1 + 1]
            sub_orig = sub.copy()
            for old_pid, new_state in replace_targets.items():
                new_pid = _ensure_pid(new_state)
                if new_pid == old_pid:
                    continue
                mask = sub_orig == old_pid
                cnt = int(np.count_nonzero(mask))
                if cnt > 0:
                    sub[mask] = new_pid
                    sec_changed += cnt

        if do_fill and fill_block is not None:
            fill_pid = _ensure_pid(fill_block)
            sub_f = grid[fill_ly0 : fill_ly1 + 1, blz0 : blz1 + 1, blx0 : blx1 + 1]
            diff_cnt = int(np.count_nonzero(sub_f != fill_pid))
            if diff_cnt > 0:
                sub_f[...] = fill_pid
                sec_changed += diff_cnt

        for lx, ly, lz, st_str in sec_points:
            target_pid = _ensure_pid(st_str)
            if int(grid[ly, lz, lx]) != target_pid:
                grid[ly, lz, lx] = target_pid
                sec_changed += 1

        if sec_changed > 0:
            total_modified += sec_changed
            for be_idx, blx, bly, blz, orig_bname in sec_be_orig_names:
                new_bname = base_names[int(grid[bly, blz, blx])]
                if new_bname != orig_bname:
                    orphaned_be_indices.add(be_idx)
            # Compact and deduplicate section palette before re-encoding.
            used_ids = np.unique(grid).tolist()
            new_palette: List[Compound] = []
            canon_to_new: Dict[str, int] = {}
            remap = np.zeros(len(palette_entries), dtype=np.int32)
            for old_id in used_ids:
                canon = full_names[old_id]
                mapped_id = canon_to_new.get(canon)
                if mapped_id is None:
                    mapped_id = len(new_palette)
                    canon_to_new[canon] = mapped_id
                    new_palette.append(palette_entries[old_id])
                remap[old_id] = mapped_id
            compacted_grid = remap[grid]
            block_states["palette"] = NbtList[Compound](new_palette)
            if len(new_palette) == 1:
                block_states.pop("data", None)
            else:
                block_states["data"] = LongArray(encode_anvil_section_indices(compacted_grid, len(new_palette)))

    if total_modified > 0:
        if orphaned_be_indices and isinstance(block_entities, (list, NbtList)):
            root["block_entities"] = NbtList[Compound](
                [be for idx, be in enumerate(block_entities) if idx not in orphaned_be_indices]
            )
        root["isLightOn"] = Byte(0)
        root.pop("Heightmaps", None)
    return total_modified


def _atomic_fsync_dir(dir_path: Path) -> None:
    try:
        dir_fd = os.open(str(dir_path), os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except OSError:
        pass


def _parse_mca_sector_table(raw_mca: bytearray, filename: str) -> Tuple[Dict[int, Tuple[int, int, int]], List[int]]:
    """Parse 8192-byte Anvil header and validate fail-closed sector occupancy."""
    if len(raw_mca) < 8192:
        raise ValueError(f"Region file {filename} is truncated ({len(raw_mca)} bytes; expected >= 8192).")
    total_sectors = len(raw_mca) // 4096
    owner: List[int] = [-1] * total_sectors
    owner[0] = -2
    owner[1] = -2
    slots: Dict[int, Tuple[int, int, int]] = {}
    for slot in range(1024):
        off = slot * 4
        b0, b1, b2, count = raw_mca[off : off + 4]
        sec_offset = (b0 << 16) | (b1 << 8) | b2
        ts = struct.unpack_from(">I", raw_mca, 4096 + off)[0]
        if sec_offset == 0 or count == 0:
            continue
        if sec_offset < 2 or sec_offset + count > total_sectors:
            raise ValueError(
                f"Region file {filename} slot {slot} has invalid sector range [{sec_offset}, {sec_offset + count}) "
                f"(file sectors={total_sectors})."
            )
        for sec in range(sec_offset, sec_offset + count):
            if owner[sec] != -1:
                raise ValueError(
                    f"Region file {filename} has overlapping sector {sec} claimed by slots {owner[sec]} and {slot}."
                )
            owner[sec] = slot
        slots[slot] = (sec_offset, count, ts)
    return slots, owner


def _apply_sector_mutation(
    raw_mca: bytearray,
    slots: Dict[int, Tuple[int, int, int]],
    owner: List[int],
    target_slot: int,
    new_record: Optional[bytes],
    timestamp: int,
) -> Tuple[Optional[int], int]:
    """Update a single chunk slot in raw_mca using in-place reuse, first-fit free gap, or append."""
    old_entry = slots.get(target_slot)
    old_offset, old_count = (old_entry[0], old_entry[1]) if old_entry is not None else (0, 0)

    if new_record is None:
        if old_offset >= 2 and old_count > 0:
            raw_mca[old_offset * 4096 : (old_offset + old_count) * 4096] = b"\x00" * (old_count * 4096)
            for sec in range(old_offset, old_offset + old_count):
                owner[sec] = -1
        raw_mca[target_slot * 4 : target_slot * 4 + 4] = b"\x00\x00\x00\x00"
        raw_mca[4096 + target_slot * 4 : 4096 + target_slot * 4 + 4] = b"\x00\x00\x00\x00"
        slots.pop(target_slot, None)
        return None, 0

    if len(new_record) == 0 or len(new_record) % 4096 != 0:
        raise ValueError("Chunk record must be a non-empty multiple of 4096 bytes.")
    sectors_needed = len(new_record) // 4096
    if sectors_needed > 255:
        raise ValueError(f"Inline chunk record exceeds 255-sector limit ({sectors_needed} sectors).")

    if old_offset >= 2 and sectors_needed <= old_count:
        start_byte = old_offset * 4096
        raw_mca[start_byte : start_byte + len(new_record)] = new_record
        if sectors_needed < old_count:
            freed_start = old_offset + sectors_needed
            freed_count = old_count - sectors_needed
            raw_mca[freed_start * 4096 : (old_offset + old_count) * 4096] = b"\x00" * (freed_count * 4096)
            for sec in range(freed_start, old_offset + old_count):
                owner[sec] = -1
        new_offset = old_offset
    else:
        if old_offset >= 2 and old_count > 0:
            raw_mca[old_offset * 4096 : (old_offset + old_count) * 4096] = b"\x00" * (old_count * 4096)
            for sec in range(old_offset, old_offset + old_count):
                owner[sec] = -1

        run_start: Optional[int] = None
        run_len = 0
        for sec in range(2, len(owner)):
            if owner[sec] == -1:
                if run_len == 0:
                    run_start = sec
                run_len += 1
                if run_len == sectors_needed:
                    break
            else:
                run_start = None
                run_len = 0

        if run_start is not None and run_len == sectors_needed:
            new_offset = run_start
            raw_mca[new_offset * 4096 : (new_offset + sectors_needed) * 4096] = new_record
            for sec in range(new_offset, new_offset + sectors_needed):
                owner[sec] = target_slot
        else:
            if len(raw_mca) != len(owner) * 4096:
                raise ValueError(
                    f"Region buffer/sector table length mismatch: {len(raw_mca)} bytes vs {len(owner)} sectors."
                )
            new_offset = len(owner)
            if new_offset >= (1 << 24):
                raise ValueError(f"Region file sector offset overflow: {new_offset} >= 16777216.")
            raw_mca.extend(new_record)
            owner.extend([target_slot] * sectors_needed)

    loc_bytes = bytes([(new_offset >> 16) & 0xFF, (new_offset >> 8) & 0xFF, new_offset & 0xFF, sectors_needed])
    raw_mca[target_slot * 4 : target_slot * 4 + 4] = loc_bytes
    struct.pack_into(">I", raw_mca, 4096 + target_slot * 4, timestamp & 0xFFFFFFFF)
    slots[target_slot] = (new_offset, sectors_needed, timestamp & 0xFFFFFFFF)
    return new_offset, sectors_needed


def _compact_mca_buffer(
    raw_mca: bytearray,
    slots: Dict[int, Tuple[int, int, int]],
) -> Tuple[bytearray, Dict[int, Tuple[int, int, int]]]:
    """Repack all active chunk sectors contiguously from sector 2 preserving payloads and timestamps."""
    compacted = bytearray(8192)
    new_slots: Dict[int, Tuple[int, int, int]] = {}
    next_sector = 2
    for slot in sorted(slots.keys()):
        old_offset, count, ts = slots[slot]
        chunk_slice = raw_mca[old_offset * 4096 : (old_offset + count) * 4096]
        if next_sector >= (1 << 24):
            raise ValueError(f"Region compaction sector overflow at slot {slot}.")
        compacted.extend(chunk_slice)
        compacted[slot * 4 : slot * 4 + 4] = bytes(
            [(next_sector >> 16) & 0xFF, (next_sector >> 8) & 0xFF, next_sector & 0xFF, count]
        )
        struct.pack_into(">I", compacted, 4096 + slot * 4, ts & 0xFFFFFFFF)
        new_slots[slot] = (next_sector, count, ts)
        next_sector += count
    return compacted, new_slots


def _split_replace_spec(spec: str) -> Tuple[str, str]:
    """Split OLD=NEW replace spec on the first '=' outside '[...]' blockstate brackets."""
    depth = 0
    for idx, ch in enumerate(spec):
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth < 0:
                raise ValueError(f"Invalid --replace argument {spec!r}; unmatched ']'.")
        elif ch == "=" and depth == 0:
            old_b = spec[:idx].strip()
            new_b = spec[idx + 1 :].strip()
            if not old_b or not new_b:
                raise ValueError(f"Invalid --replace argument {spec!r}; empty block name.")
            return old_b, new_b
    if depth != 0:
        raise ValueError(f"Invalid --replace argument {spec!r}; unmatched '['.")
    raise ValueError(f"Invalid --replace argument {spec!r}; expected OLD=NEW.")


def patch_mca(
    region_path: str | Path,
    replace: Optional[Dict[str, str]] = None,
    box: Optional[Tuple[int, int, int, int, int, int]] = None,
    fill_block: Optional[str] = None,
    set_blocks: Optional[Sequence[Tuple[int, int, int, str]]] = None,
    delete_chunks: Optional[Sequence[Tuple[int, int]]] = None,
    compression: str = "keep",
    compact: bool = False,
    y_min: Optional[int] = None,
    y_max: Optional[int] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Patch blocks, delete chunks, recompress (zlib/lz4), or compact Anvil .mca files atomically."""
    t0 = time.perf_counter()
    comp_mode = compression.lower()
    if comp_mode not in ("keep", "zlib", "lz4"):
        raise ValueError(f"Unsupported compression mode {compression!r}; expected 'keep', 'zlib', or 'lz4'.")
    if fill_block is not None and box is None:
        raise ValueError("--fill requires --box X1 Y1 Z1 X2 Y2 Z2.")
    if y_min is not None and y_max is not None and y_max < y_min:
        raise ValueError(f"y_max ({y_max}) must be >= y_min ({y_min}).")

    replace_rules: Dict[str, str] = dict(replace or {})
    box_bounds: Optional[Tuple[int, int, int, int, int, int]] = None
    if box is not None:
        bx0, bx1 = sorted((int(box[0]), int(box[3])))
        by0, by1 = sorted((int(box[1]), int(box[4])))
        bz0, bz1 = sorted((int(box[2]), int(box[5])))
        box_bounds = (bx0, by0, bz0, bx1, by1, bz1)

    if box_bounds is not None:
        eff_y_min = max(box_bounds[1], y_min) if y_min is not None else box_bounds[1]
        eff_y_max = min(box_bounds[4], y_max) if y_max is not None else box_bounds[4]
    else:
        eff_y_min = y_min if y_min is not None else -64
        eff_y_max = y_max if y_max is not None else 319

    delete_set: set[Tuple[int, int]] = {(int(cx), int(cz)) for cx, cz in (delete_chunks or ())}
    set_by_chunk: Dict[Tuple[int, int], List[Tuple[int, int, int, str]]] = {}
    for wx, wy, wz, state_str in set_blocks or ():
        set_by_chunk.setdefault((int(wx) >> 4, int(wz) >> 4), []).append((int(wx), int(wy), int(wz), str(state_str)))

    target = Path(region_path)
    if box_bounds is not None and not delete_set and not set_by_chunk and comp_mode == "keep" and not compact:
        region_files = _resolve_region_files(
            target,
            min_chunk_x=box_bounds[0] >> 4,
            max_chunk_x=box_bounds[3] >> 4,
            min_chunk_z=box_bounds[2] >> 4,
            max_chunk_z=box_bounds[5] >> 4,
        )
    else:
        region_files = _resolve_region_files(target)

    target_comp_id = 2 if comp_mode == "zlib" else (4 if comp_mode == "lz4" else None)

    files_modified = 0
    total_chunks_patched = 0
    total_chunks_deleted = 0
    total_chunks_recompressed = 0
    total_blocks_modified = 0
    file_reports: List[Dict[str, Any]] = []

    for mca_path in region_files:
        match = MCA_FILENAME_RE.match(mca_path.name)
        if not match:
            continue
        rx, rz = int(match.group(1)), int(match.group(2))
        orig_bytes = mca_path.read_bytes()
        orig_size = len(orig_bytes)
        raw_mca = bytearray(orig_bytes)
        slots, owner = _parse_mca_sector_table(raw_mca, mca_path.name)
        if len(raw_mca) % 4096 != 0:
            raw_mca.extend(b"\x00" * (4096 - (len(raw_mca) % 4096)))
            extra_sectors = (len(raw_mca) // 4096) - len(owner)
            if extra_sectors > 0:
                owner.extend([-1] * extra_sectors)

        sibling_hashes: Dict[int, Tuple[str, int]] = {}
        for slot, (sec_off, sec_cnt, ts) in slots.items():
            raw_slice = bytes(raw_mca[sec_off * 4096 : (sec_off + sec_cnt) * 4096])
            sibling_hashes[slot] = (hashlib.sha256(raw_slice).hexdigest(), ts)

        modified_slots: set[int] = set()
        deleted_slots: set[int] = set()
        pending_mcc: List[Tuple[Path, bytes]] = []
        stale_mcc: List[Path] = []
        file_blocks_mod = 0
        file_chunks_patched = 0
        file_chunks_deleted = 0
        file_chunks_recompressed = 0
        now_ts = int(time.time())

        with RegionFile(mca_path, region_coords=(rx, rz)) as rf:
            for hdr in rf.chunks:
                slot = hdr.local_x + (hdr.local_z << 5)
                ckey = (hdr.chunk_x, hdr.chunk_z)

                if ckey in delete_set:
                    _apply_sector_mutation(raw_mca, slots, owner, slot, None, now_ts)
                    deleted_slots.add(slot)
                    file_chunks_deleted += 1
                    mcc_path = mca_path.parent / f"c.{hdr.chunk_x}.{hdr.chunk_z}.mcc"
                    if mcc_path.is_file():
                        stale_mcc.append(mcc_path)
                    continue

                chunk_points = set_by_chunk.get(ckey, [])
                chunk_x0 = hdr.chunk_x << 4
                chunk_x1 = chunk_x0 + 15
                chunk_z0 = hdr.chunk_z << 4
                chunk_z1 = chunk_z0 + 15
                overlaps_box = (
                    box_bounds is None
                    or not (chunk_x1 < box_bounds[0] or chunk_x0 > box_bounds[3] or chunk_z1 < box_bounds[2] or chunk_z0 > box_bounds[5])
                )
                need_block_inspect = (
                    bool(chunk_points)
                    or (overlaps_box and (bool(replace_rules) or fill_block is not None))
                )
                need_recompress_check = target_comp_id is not None

                if not need_block_inspect and not need_recompress_check:
                    continue

                nbt_file, orig_comp_type, was_external = rf.read_chunk(hdr)
                blocks_changed = 0
                if need_block_inspect:
                    root = _chunk_root_compound(nbt_file)
                    blocks_changed = _mutate_118_chunk_sections(
                        root=root,
                        chunk_x=hdr.chunk_x,
                        chunk_z=hdr.chunk_z,
                        replace_rules=replace_rules,
                        box_bounds=box_bounds,
                        fill_block=fill_block,
                        set_points=chunk_points,
                        eff_y_min=eff_y_min,
                        eff_y_max=eff_y_max,
                    )

                final_comp_type = target_comp_id if target_comp_id is not None else orig_comp_type
                comp_changed = final_comp_type != orig_comp_type
                if blocks_changed == 0 and not comp_changed:
                    continue

                nbt_buf = io.BytesIO()
                nbt_file.write(nbt_buf)
                compressed = _compress_anvil_stream(nbt_buf.getvalue(), final_comp_type)
                mcc_path = mca_path.parent / f"c.{hdr.chunk_x}.{hdr.chunk_z}.mcc"
                if 5 + len(compressed) > 255 * 4096:
                    pending_mcc.append((mcc_path, compressed))
                    entry = struct.pack(">IB", 1, final_comp_type | 0x80)
                    record = entry + b"\x00" * (4096 - len(entry))
                else:
                    if was_external and mcc_path.is_file():
                        stale_mcc.append(mcc_path)
                    entry = struct.pack(">IB", 1 + len(compressed), final_comp_type) + compressed
                    sec_needed = (len(entry) + 4095) // 4096
                    record = entry + b"\x00" * (sec_needed * 4096 - len(entry))

                _apply_sector_mutation(raw_mca, slots, owner, slot, record, now_ts)
                modified_slots.add(slot)
                file_blocks_mod += blocks_changed
                if blocks_changed > 0:
                    file_chunks_patched += 1
                if comp_changed:
                    file_chunks_recompressed += 1

        compacted_applied = False
        if compact:
            new_buf, new_slots = _compact_mca_buffer(raw_mca, slots)
            if bytes(new_buf) != bytes(raw_mca):
                raw_mca = new_buf
                slots = new_slots
                compacted_applied = True

        file_changed = bool(modified_slots or deleted_slots or compacted_applied)
        if file_changed and not dry_run:
            # 1. Commit any external .mcc spillover files atomically before replacing .mca.
            for mcc_target, mcc_data in pending_mcc:
                mcc_tmp = mcc_target.parent / f".{mcc_target.name}.tmp.{os.getpid()}.{secrets.token_hex(4)}"
                try:
                    with mcc_tmp.open("wb") as fp:
                        fp.write(mcc_data)
                        fp.flush()
                        os.fsync(fp.fileno())
                    os.replace(mcc_tmp, mcc_target)
                except Exception:
                    mcc_tmp.unlink(missing_ok=True)
                    raise

            # 2. Write patched .mca to sibling temp file, fsync, pre-commit verify, then os.replace().
            orig_mode = stat.S_IMODE(mca_path.stat().st_mode)
            tmp_path = mca_path.parent / f".{mca_path.name}.tmp.{os.getpid()}.{secrets.token_hex(4)}"
            try:
                with tmp_path.open("wb") as fp:
                    fp.write(raw_mca)
                    fp.flush()
                    os.fsync(fp.fileno())

                # Pre-commit verification: check header integrity, modified chunk decode, and sibling byte parity.
                with RegionFile(tmp_path, region_coords=(rx, rz)) as verify_rf:
                    if verify_rf.corrupted_reason is not None:
                        raise ValueError(f"Pre-commit verification failed: {verify_rf.corrupted_reason}")
                    verify_by_slot = {h.local_x + (h.local_z << 5): h for h in verify_rf.chunks}
                    for mslot in modified_slots:
                        if mslot not in verify_by_slot:
                            raise ValueError(f"Pre-commit verification missing modified slot {mslot}.")
                        verify_rf.read_chunk(verify_by_slot[mslot], verify_lz4_checksum=True)
                    for dslot in deleted_slots:
                        if dslot in verify_by_slot:
                            raise ValueError(f"Pre-commit verification found deleted slot {dslot} still present.")

                verify_bytes = tmp_path.read_bytes()
                verify_slots, _ = _parse_mca_sector_table(bytearray(verify_bytes), tmp_path.name)
                for s_slot, (expected_sha, expected_ts) in sibling_hashes.items():
                    if s_slot in modified_slots or s_slot in deleted_slots:
                        continue
                    if s_slot not in verify_slots:
                        raise ValueError(f"Pre-commit verification lost untouched sibling slot {s_slot}.")
                    v_off, v_cnt, v_ts = verify_slots[s_slot]
                    v_slice = verify_bytes[v_off * 4096 : (v_off + v_cnt) * 4096]
                    if hashlib.sha256(v_slice).hexdigest() != expected_sha or v_ts != expected_ts:
                        raise ValueError(f"Pre-commit verification detected sibling corruption at slot {s_slot}.")

                os.chmod(tmp_path, orig_mode)
                os.replace(tmp_path, mca_path)
                _atomic_fsync_dir(mca_path.parent)
                for old_mcc in stale_mcc:
                    old_mcc.unlink(missing_ok=True)
            except Exception:
                tmp_path.unlink(missing_ok=True)
                raise

        if file_changed:
            files_modified += 1
        total_chunks_patched += file_chunks_patched
        total_chunks_deleted += file_chunks_deleted
        total_chunks_recompressed += file_chunks_recompressed
        total_blocks_modified += file_blocks_mod
        file_reports.append(
            {
                "file": str(mca_path),
                "region": [rx, rz],
                "modified": file_changed,
                "chunks_patched": file_chunks_patched,
                "chunks_deleted": file_chunks_deleted,
                "chunks_recompressed": file_chunks_recompressed,
                "blocks_modified": file_blocks_mod,
                "compacted": compacted_applied,
                "size_before_bytes": orig_size,
                "size_after_bytes": len(raw_mca),
            }
        )

    return {
        "source": str(target),
        "dry_run": dry_run,
        "compression": comp_mode,
        "compact": compact,
        "files_scanned": len(region_files),
        "files_modified": files_modified,
        "chunks_patched": total_chunks_patched,
        "chunks_deleted": total_chunks_deleted,
        "chunks_recompressed": total_chunks_recompressed,
        "blocks_modified": total_blocks_modified,
        "elapsed_seconds": round(time.perf_counter() - t0, 4),
        "files": file_reports,
    }


def _load_nbt_file(path: Path, kind: str) -> Tuple[nbtlib.File, bool]:
    """Load a GZip or uncompressed NBT file, raising a descriptive ValueError on corruption."""
    if not path.is_file():
        raise FileNotFoundError(f"{kind} file does not exist: {path}")
    file_size = path.stat().st_size
    if file_size == 0:
        raise ValueError(f"Invalid NBT/GZip {kind} file '{path.name}': file is empty (0 bytes).")
    try:
        with path.open("rb") as probe:
            raw_header = probe.read(2)
        is_gzipped = raw_header == b"\x1f\x8b"
        if is_gzipped:
            with gzip.open(path, "rb") as gz:
                nbt_root = nbtlib.File.parse(gz)
        else:
            with path.open("rb") as fp:
                nbt_root = nbtlib.File.parse(fp)
    except Exception as exc:
        raise ValueError(f"Invalid NBT/GZip {kind} file '{path.name}': {exc}") from exc
    if not isinstance(nbt_root, Compound):
        raise ValueError(f"Invalid NBT {kind} file '{path.name}': root tag is not an NBT Compound.")
    return nbt_root, is_gzipped


def _safe_nbt_int(
    container: Compound,
    key: str,
    errors: List[str],
    default: int = 0,
    required: bool = False,
) -> int:
    if key not in container:
        if required:
            errors.append(f"Missing required integer NBT tag '{key}'.")
        return default
    raw = container[key]
    if isinstance(raw, (Byte, Short, Int, Long)):
        return int(raw)
    errors.append(f"NBT tag '{key}' expected integer tag, got {type(raw).__name__}.")
    return default


# ---------------------------------------------------------------------------
# Sponge Schematic v3 Builder & v2/v3 Round-Trip Inspector
# ---------------------------------------------------------------------------


def encode_varints(values: Sequence[int] | np.ndarray) -> bytes:
    """Encode non-negative 32-bit integers into Sponge Schematic VarInt bytes using NumPy."""
    arr = np.asarray(values, dtype=np.int64).ravel()
    if arr.size == 0:
        return b""
    if int(arr.min()) < 0:
        raise ValueError("Palette index cannot be negative.")
    vmax = int(arr.max())
    if vmax < 128:
        return arr.astype(np.uint8).tobytes()
    if vmax > 0xFFFFFFFF:
        raise ValueError(f"VarInt value exceeds 32-bit unsigned range: {vmax}")

    u = arr.astype(np.uint32, copy=False)
    if vmax < (1 << 14):
        n_cols = 2
    elif vmax < (1 << 21):
        n_cols = 3
    elif vmax < (1 << 28):
        n_cols = 4
    else:
        n_cols = 5

    mat = np.empty((u.size, n_cols), dtype=np.uint8)
    mask = np.empty((u.size, n_cols), dtype=bool)
    cur = u
    for c in range(n_cols):
        nxt = cur >> np.uint32(7)
        has_more = nxt != 0
        mat[:, c] = (cur & np.uint32(0x7F)).astype(np.uint8) | (
            has_more.astype(np.uint8) << np.uint8(7)
        )
        mask[:, c] = True if c == 0 else (u >= np.uint32(1 << (7 * c)))
        cur = nxt
    return mat[mask].tobytes()


def decode_varints(byte_array: Sequence[int] | bytes | np.ndarray, expected_count: int) -> List[int]:
    if expected_count == 0:
        return []
    if isinstance(byte_array, (bytes, bytearray, memoryview)):
        raw_u8 = np.frombuffer(byte_array, dtype=np.uint8)
    else:
        arr = np.asarray(byte_array)
        if arr.dtype == np.int8:
            raw_u8 = arr.view(np.uint8)
        elif arr.dtype == np.uint8:
            raw_u8 = arr
        else:
            raw_u8 = (arr.astype(np.int64, copy=False) & 0xFF).astype(np.uint8)

    # Fast path: single-byte VarInts (no continuation bit set).
    if raw_u8.size == expected_count and not bool(np.any(raw_u8 & np.uint8(0x80))):
        return raw_u8.astype(np.int32).tolist()

    raw_bytes = raw_u8.tobytes()
    out: List[int] = []
    idx = 0
    total = len(raw_bytes)
    while idx < total and len(out) < expected_count:
        val = 0
        shift = 0
        while True:
            if idx >= total:
                raise ValueError("Truncated VarInt stream in schematic BlockData.")
            b = raw_bytes[idx]
            idx += 1
            val |= (b & 0x7F) << shift
            if (b & 0x80) == 0:
                break
            shift += 7
            if shift >= 35:
                raise ValueError("VarInt exceeds 5 bytes in schematic BlockData.")
        out.append(val)
    if len(out) != expected_count:
        raise ValueError(f"Expected {expected_count} VarInt entries, decoded {len(out)}.")
    return out


@dataclass
class SchematicData:
    version: int
    data_version: int
    width: int
    height: int
    length: int
    offset: List[int]
    metadata: Dict[str, Any]
    palette: Dict[str, int]
    block_indices: List[int]
    block_entities: List[Dict[str, Any]] = field(default_factory=list)


class SchematicCanvas:
    """Mutable YZX voxel canvas for constructing Sponge Schematic v3 structures."""

    def __init__(self, width: int, height: int, length: int, offset: Optional[List[int]] = None) -> None:
        self.width = width
        self.height = height
        self.length = length
        self.offset = offset if offset is not None else [-(width // 2), 0, -(length // 2)]
        self.palette: Dict[str, int] = {"minecraft:air": 0}
        self.blocks: List[int] = [0] * (width * height * length)
        self.block_entities: List[Dict[str, Any]] = []

    def _pid(self, state: str) -> int:
        existing = self.palette.get(state)
        if existing is not None:
            return existing
        pid = len(self.palette)
        self.palette[state] = pid
        return pid

    def set_block(self, x: int, y: int, z: int, state: str) -> None:
        if not (0 <= x < self.width and 0 <= y < self.height and 0 <= z < self.length):
            raise IndexError(f"Coordinate ({x}, {y}, {z}) out of bounds ({self.width}, {self.height}, {self.length}).")
        idx = x + z * self.width + y * self.width * self.length
        self.blocks[idx] = self._pid(state)

    def fill(self, x0: int, y0: int, z0: int, x1: int, y1: int, z1: int, state: str) -> None:
        pid = self._pid(state)
        for y in range(y0, y1 + 1):
            y_off = y * self.width * self.length
            for z in range(z0, z1 + 1):
                z_off = y_off + z * self.width
                for x in range(x0, x1 + 1):
                    self.blocks[z_off + x] = pid

    def add_block_entity(self, x: int, y: int, z: int, be_id: str, data: Optional[Dict[str, Any]] = None) -> None:
        self.block_entities.append(
            {
                "Pos": [x, y, z],
                "Id": be_id,
                "Data": data or {},
            }
        )

    def to_schematic(self, name: str, author: str = "OmniSMP", data_version: int = 4189) -> SchematicData:
        return SchematicData(
            version=3,
            data_version=data_version,
            width=self.width,
            height=self.height,
            length=self.length,
            offset=list(self.offset),
            metadata={
                "Name": name,
                "Author": author,
                "Date": int(time.time() * 1000),
            },
            palette=dict(self.palette),
            block_indices=list(self.blocks),
            block_entities=list(self.block_entities),
        )


def build_preset_schematic(preset: str, data_version: int = 4189, author: str = "OmniSMP") -> SchematicData:
    if preset == "spawn_pedestal":
        canvas = SchematicCanvas(width=11, height=7, length=11, offset=[-5, 0, -5])
        # Base platform (y=0)
        canvas.fill(1, 0, 1, 9, 0, 9, "minecraft:polished_deepslate")
        canvas.fill(2, 0, 2, 8, 0, 8, "minecraft:deepslate_bricks")
        # Perimeter stairs facing inward around the outer edge
        for i in range(2, 9):
            canvas.set_block(i, 0, 0, "minecraft:deepslate_brick_stairs[facing=south,half=bottom]")
            canvas.set_block(i, 0, 10, "minecraft:deepslate_brick_stairs[facing=north,half=bottom]")
            canvas.set_block(0, 0, i, "minecraft:deepslate_brick_stairs[facing=east,half=bottom]")
            canvas.set_block(10, 0, i, "minecraft:deepslate_brick_stairs[facing=west,half=bottom]")
        # Corner slabs
        for cx in (1, 9):
            for cz in (1, 9):
                canvas.set_block(cx, 0, cz, "minecraft:chiseled_deepslate")
                canvas.set_block(cx, 1, cz, "minecraft:deepslate_brick_wall")
                canvas.set_block(cx, 2, cz, "minecraft:deepslate_brick_wall")
                canvas.set_block(cx, 3, cz, "minecraft:lantern[hanging=false]")
        # Raised inner tier (y=1)
        canvas.fill(3, 1, 3, 7, 1, 7, "minecraft:quartz_bricks")
        canvas.set_block(3, 1, 3, "minecraft:sea_lantern")
        canvas.set_block(7, 1, 3, "minecraft:sea_lantern")
        canvas.set_block(3, 1, 7, "minecraft:sea_lantern")
        canvas.set_block(7, 1, 7, "minecraft:sea_lantern")
        # Inner step edges
        for i in range(4, 7):
            canvas.set_block(i, 1, 2, "minecraft:quartz_stairs[facing=south,half=bottom]")
            canvas.set_block(i, 1, 8, "minecraft:quartz_stairs[facing=north,half=bottom]")
            canvas.set_block(2, 1, i, "minecraft:quartz_stairs[facing=east,half=bottom]")
            canvas.set_block(8, 1, i, "minecraft:quartz_stairs[facing=west,half=bottom]")
        # Central plinth (y=2..5)
        canvas.fill(4, 2, 4, 6, 2, 6, "minecraft:smooth_quartz")
        canvas.set_block(5, 2, 5, "minecraft:gold_block")
        canvas.set_block(5, 3, 5, "minecraft:beacon")
        canvas.add_block_entity(5, 3, 5, "minecraft:beacon", {"Levels": 1})
        canvas.set_block(4, 3, 5, "minecraft:quartz_slab[type=bottom]")
        canvas.set_block(6, 3, 5, "minecraft:quartz_slab[type=bottom]")
        canvas.set_block(5, 3, 4, "minecraft:quartz_slab[type=bottom]")
        canvas.set_block(5, 3, 6, "minecraft:quartz_slab[type=bottom]")
        # Floating halo ring above beacon (y=6)
        canvas.set_block(5, 6, 5, "minecraft:white_stained_glass")
        for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            canvas.set_block(5 + dx, 6, 5 + dz, "minecraft:end_rod[facing=up]")
        return canvas.to_schematic(name="OmniSMP Spawn Pedestal", author=author, data_version=data_version)

    if preset == "arena_pillar":
        canvas = SchematicCanvas(width=7, height=13, length=7, offset=[-3, 0, -3])
        # Heavy stone base (y=0..1)
        canvas.fill(1, 0, 1, 5, 0, 5, "minecraft:polished_blackstone_bricks")
        canvas.fill(2, 1, 2, 4, 1, 4, "minecraft:deepslate_tiles")
        for i in range(2, 5):
            canvas.set_block(i, 0, 0, "minecraft:polished_blackstone_brick_stairs[facing=south,half=bottom]")
            canvas.set_block(i, 0, 6, "minecraft:polished_blackstone_brick_stairs[facing=north,half=bottom]")
            canvas.set_block(0, 0, i, "minecraft:polished_blackstone_brick_stairs[facing=east,half=bottom]")
            canvas.set_block(6, 0, i, "minecraft:polished_blackstone_brick_stairs[facing=west,half=bottom]")
        # Pillar shaft (y=2..9)
        for y in range(2, 10):
            canvas.fill(2, y, 2, 4, y, 4, "minecraft:obsidian")
            if y % 3 == 0:
                canvas.set_block(2, y, 2, "minecraft:crying_obsidian")
                canvas.set_block(4, y, 2, "minecraft:crying_obsidian")
                canvas.set_block(2, y, 4, "minecraft:crying_obsidian")
                canvas.set_block(4, y, 4, "minecraft:crying_obsidian")
            canvas.set_block(3, y, 1, "minecraft:iron_bars")
            canvas.set_block(3, y, 5, "minecraft:iron_bars")
            canvas.set_block(1, y, 3, "minecraft:iron_bars")
            canvas.set_block(5, y, 3, "minecraft:iron_bars")
        # Capital and brazier crown (y=10..12)
        canvas.fill(1, 10, 1, 5, 10, 5, "minecraft:gilded_blackstone")
        canvas.fill(2, 11, 2, 4, 11, 4, "minecraft:polished_blackstone_bricks")
        canvas.set_block(3, 11, 3, "minecraft:soul_soil")
        canvas.set_block(3, 12, 3, "minecraft:soul_lantern[hanging=false]")
        for cx in (1, 5):
            for cz in (1, 5):
                canvas.set_block(cx, 11, cz, "minecraft:polished_blackstone_brick_slab[type=bottom]")
        return canvas.to_schematic(name="OmniSMP Arena Pillar", author=author, data_version=data_version)

    raise ValueError(f"Unknown schematic preset: {preset!r}. Expected 'arena_pillar' or 'spawn_pedestal'.")


def _nbt_to_python(tag: Any) -> Any:
    if isinstance(tag, Compound):
        return {str(k): _nbt_to_python(v) for k, v in tag.items()}
    if isinstance(tag, (Byte, Short, Int, Long)):
        return int(tag)
    if isinstance(tag, (nbtlib.Float, nbtlib.Double)):
        return float(tag)
    if isinstance(tag, String):
        return str(tag)
    if isinstance(tag, (ByteArray, IntArray, LongArray)):
        return [int(v) for v in tag]
    if isinstance(tag, (NbtList, list, tuple)):
        return [_nbt_to_python(v) for v in tag]
    return tag


def _python_to_nbt_value(val: Any) -> Any:
    if isinstance(val, nbtlib.Base):
        return val
    if isinstance(val, bool):
        return nbtlib.Byte(1 if val else 0)
    if isinstance(val, int):
        if -2147483648 <= val <= 2147483647:
            return Int(val)
        return Long(val)
    if isinstance(val, float):
        return nbtlib.Double(val)
    if isinstance(val, str):
        return String(val)
    if isinstance(val, dict):
        return _python_to_nbt_compound(val)
    if isinstance(val, (list, tuple)):
        if not val:
            return NbtList()
        converted = [_python_to_nbt_value(v) for v in val]
        first_type = type(converted[0])
        if all(type(v) is first_type for v in converted):
            return NbtList[first_type](converted)
        return NbtList[String]([String(str(v)) for v in val])
    return String(str(val))


def _python_to_nbt_compound(mapping: Dict[str, Any]) -> Compound:
    comp = Compound()
    for key, val in mapping.items():
        if val is not None:
            comp[str(key)] = _python_to_nbt_value(val)
    return comp


def save_schem_v3(schem: SchematicData, out_path: Path) -> Path:
    """Write a GZip-compressed Sponge Schematic v3 (.schem) file."""
    for axis_name, dim in (("width", schem.width), ("height", schem.height), ("length", schem.length)):
        if dim <= 0 or dim > 32767:
            raise ValueError(
                f"Sponge Schematic v3 {axis_name} ({dim}) must be between 1 and 32767 (signed NBT Short limit)."
            )
    expected_len = schem.width * schem.height * schem.length
    if len(schem.block_indices) != expected_len:
        raise ValueError(
            f"Schematic block_indices length ({len(schem.block_indices)}) != volume ({expected_len})."
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    raw_varints = encode_varints(schem.block_indices)
    signed_bytes = np.frombuffer(raw_varints, dtype=np.int8)

    palette_tag = Compound({state: Int(idx) for state, idx in schem.palette.items()})
    be_list = NbtList[Compound]()
    for be in schem.block_entities:
        be_list.append(
            Compound(
                {
                    "Pos": IntArray([int(v) for v in be["Pos"]]),
                    "Id": String(str(be["Id"])),
                    "Data": _python_to_nbt_compound(be.get("Data", {})),
                }
            )
        )

    meta_tag = Compound(
        {
            "Name": String(str(schem.metadata.get("Name", "OmniSMP Schematic"))),
            "Author": String(str(schem.metadata.get("Author", "OmniSMP"))),
            "Date": Long(int(schem.metadata.get("Date", int(time.time() * 1000)))),
        }
    )

    schematic_compound = Compound(
        {
            "Version": Int(3),
            "DataVersion": Int(int(schem.data_version)),
            "Metadata": meta_tag,
            "Width": Short(int(schem.width)),
            "Height": Short(int(schem.height)),
            "Length": Short(int(schem.length)),
            "Offset": IntArray([int(v) for v in schem.offset[:3]]),
            "Blocks": Compound(
                {
                    "Palette": palette_tag,
                    "Data": ByteArray(signed_bytes),
                    "BlockEntities": be_list,
                }
            ),
        }
    )

    nbt_root = nbtlib.File({"Schematic": schematic_compound})
    with gzip.open(out_path, "wb") as gz:
        nbt_root.write(gz)
    return out_path


def _parse_schem_internal(path: Path) -> Tuple[Dict[str, Any], Optional[SchematicData]]:
    nbt_root, is_gzipped = _load_nbt_file(path, "schematic")

    errors: List[str] = []
    if "Schematic" in nbt_root and isinstance(nbt_root["Schematic"], Compound):
        body = nbt_root["Schematic"]
        root_wrapper = "Schematic"
    else:
        body = nbt_root
        root_wrapper = "flat"

    version = _safe_nbt_int(body, "Version", errors, default=0, required=True)
    data_version = _safe_nbt_int(body, "DataVersion", errors, default=0, required=True)
    width = _safe_nbt_int(body, "Width", errors, default=0, required=True)
    height = _safe_nbt_int(body, "Height", errors, default=0, required=True)
    length = _safe_nbt_int(body, "Length", errors, default=0, required=True)

    dims_valid = width > 0 and height > 0 and length > 0
    expected_volume = (width * height * length) if dims_valid else 0

    if version not in (2, 3):
        errors.append(f"Unsupported schematic version: {version}")
    if data_version <= 0:
        errors.append(f"Invalid or missing DataVersion: {data_version}")
    if not dims_valid:
        errors.append(f"Invalid schematic dimensions: {width}x{height}x{length}")
    elif expected_volume > MAX_VOXEL_CELLS:
        errors.append(f"Schematic volume {expected_volume:,} exceeds safety limit ({MAX_VOXEL_CELLS:,}).")
        dims_valid = False

    offset_raw = body.get("Offset")
    offset = [0, 0, 0]
    if offset_raw is not None:
        if isinstance(offset_raw, (IntArray, list, tuple, NbtList)) and len(offset_raw) >= 3:
            try:
                offset = [int(offset_raw[0]), int(offset_raw[1]), int(offset_raw[2])]
            except (TypeError, ValueError):
                errors.append("Invalid non-integer values in Offset array.")
        else:
            errors.append(f"Malformed Offset tag: expected 3-element IntArray, got {type(offset_raw).__name__}.")

    meta_raw = body.get("Metadata", Compound())
    metadata = (
        {
            str(k): (int(v) if isinstance(v, (Byte, Short, Int, Long)) else str(v))
            for k, v in meta_raw.items()
        }
        if isinstance(meta_raw, Compound)
        else {}
    )

    palette_tag: Any = Compound()
    data_tag: Any = None
    block_entities_tag: Any = []
    if version == 3 and "Blocks" in body:
        blocks_container = body["Blocks"]
        if not isinstance(blocks_container, Compound):
            errors.append(
                f"Malformed Sponge v3 'Blocks' tag: expected NBT Compound, got {type(blocks_container).__name__}."
            )
        else:
            palette_tag = blocks_container.get("Palette", Compound())
            data_tag = blocks_container.get("Data", blocks_container.get("BlockData"))
            block_entities_tag = blocks_container.get("BlockEntities", [])
    else:
        palette_tag = body.get("Palette", Compound())
        data_tag = body.get("BlockData", body.get("Data"))
        block_entities_tag = body.get("BlockEntities", [])

    palette: Dict[str, int] = {}
    if not isinstance(palette_tag, Compound):
        errors.append(f"Malformed Palette tag: expected NBT Compound, got {type(palette_tag).__name__}.")
    else:
        for k, v in palette_tag.items():
            if not isinstance(v, (Byte, Short, Int, Long)):
                errors.append(f"Malformed palette entry '{k}': expected integer ID, got {type(v).__name__}.")
                continue
            palette[str(k)] = int(v)

    reverse_palette: Dict[int, str] = {}
    for state, pid in palette.items():
        if pid in reverse_palette:
            errors.append(f"Duplicate palette ID {pid} for '{state}' and '{reverse_palette[pid]}'.")
        reverse_palette[pid] = state

    if not isinstance(block_entities_tag, (list, tuple, NbtList)):
        errors.append(f"Malformed BlockEntities tag: expected NBT List, got {type(block_entities_tag).__name__}.")
        block_entities_tag = []

    decoded_indices: List[int] = []
    varint_byte_length = 0
    if data_tag is None:
        errors.append("Missing block data byte array.")
    elif not isinstance(data_tag, (ByteArray, bytes, bytearray, list, tuple)):
        errors.append(f"Malformed block data tag: expected ByteArray, got {type(data_tag).__name__}.")
    else:
        varint_byte_length = len(data_tag)
        if dims_valid:
            try:
                decoded_indices = decode_varints(data_tag, expected_volume)
            except (ValueError, TypeError) as exc:
                errors.append(str(exc))

    palette_freq: Counter[str] = Counter()
    unknown_ids = 0
    air_count = 0
    non_air_count = 0
    min_bx, min_by, min_bz = width, height, length
    max_bx, max_by, max_bz = -1, -1, -1

    for idx, pid in enumerate(decoded_indices):
        state = reverse_palette.get(pid)
        if state is None:
            unknown_ids += 1
            continue
        base_name = state.split("[", 1)[0]
        if base_name in AIR_BLOCKS:
            air_count += 1
            continue
        non_air_count += 1
        palette_freq[state] += 1
        y = idx // (width * length)
        rem = idx % (width * length)
        z = rem // width
        x = rem % width
        if x < min_bx:
            min_bx = x
        if x > max_bx:
            max_bx = x
        if y < min_by:
            min_by = y
        if y > max_by:
            max_by = y
        if z < min_bz:
            min_bz = z
        if z > max_bz:
            max_bz = z

    if unknown_ids > 0:
        errors.append(f"Decoded {unknown_ids} voxel(s) referencing undefined palette IDs.")

    non_air_bounds = (
        {"min": [min_bx, min_by, min_bz], "max": [max_bx, max_by, max_bz]}
        if non_air_count > 0
        else None
    )

    parsed_bes: List[Dict[str, Any]] = []
    if not isinstance(block_entities_tag, (list, tuple, NbtList)):
        errors.append(
            f"Malformed BlockEntities tag: expected NBT List, got {type(block_entities_tag).__name__}."
        )
        block_entities_count = 0
    else:
        block_entities_count = len(block_entities_tag)
        for be_idx, be in enumerate(block_entities_tag):
            if not isinstance(be, Compound):
                errors.append(
                    f"Malformed BlockEntities[{be_idx}]: expected Compound, got {type(be).__name__}."
                )
                continue
            if "Pos" not in be or "Id" not in be:
                continue
            raw_pos = be["Pos"]
            if not isinstance(raw_pos, (IntArray, list, tuple, NbtList)) or len(raw_pos) < 3:
                errors.append(
                    f"Malformed BlockEntities[{be_idx}].Pos: expected 3-element IntArray, got {type(raw_pos).__name__}."
                )
                continue
            try:
                pos_val = [int(raw_pos[0]), int(raw_pos[1]), int(raw_pos[2])]
            except (TypeError, ValueError):
                errors.append(f"Malformed BlockEntities[{be_idx}].Pos: non-integer coordinates.")
                continue
            raw_data = be.get("Data")
            if isinstance(raw_data, Compound):
                be_data = _nbt_to_python(raw_data)
            else:
                be_data = {
                    str(k): _nbt_to_python(v)
                    for k, v in be.items()
                    if str(k) not in ("Pos", "Id", "Data")
                }
            parsed_bes.append({"Pos": pos_val, "Id": str(be["Id"]), "Data": be_data})

    report = {
        "file": str(path),
        "file_size_bytes": path.stat().st_size,
        "gzipped": is_gzipped,
        "root_wrapper": root_wrapper,
        "valid": len(errors) == 0,
        "errors": errors,
        "version": version,
        "data_version": data_version,
        "dimensions": {"width": width, "height": height, "length": length, "volume": expected_volume},
        "offset": offset,
        "metadata": metadata,
        "palette_size": len(palette),
        "varint_byte_length": varint_byte_length,
        "decoded_voxel_count": len(decoded_indices),
        "non_air_blocks": non_air_count,
        "air_blocks": air_count,
        "block_entities_count": block_entities_count,
        "non_air_bounds": non_air_bounds,
        "palette_frequency": dict(palette_freq.most_common()),
    }

    schem_obj: Optional[SchematicData] = None
    if len(errors) == 0:
        schem_obj = SchematicData(
            version=version,
            data_version=data_version,
            width=width,
            height=height,
            length=length,
            offset=offset,
            metadata=metadata,
            palette=palette,
            block_indices=decoded_indices,
            block_entities=parsed_bes,
        )
    return report, schem_obj


def inspect_schem(path: Path) -> Dict[str, Any]:
    """Parse and round-trip verify a Sponge Schematic v2 or v3 (.schem) file."""
    report, _ = _parse_schem_internal(path)
    return report


def load_schem(path: Path) -> SchematicData:
    """Load a validated Sponge Schematic v2/v3 (.schem) into a SchematicData object."""
    report, schem_obj = _parse_schem_internal(path)
    if schem_obj is None:
        raise ValueError(f"Cannot load invalid schematic '{path.name}': {'; '.join(report['errors'])}")
    return schem_obj


# ---------------------------------------------------------------------------
# Production Server Config and JVM Flag Generator (Java 21 vs Java 25)
# ---------------------------------------------------------------------------


def compute_thread_budget(platform: str, cpu_cores: Optional[int]) -> Dict[str, Any]:
    """Compute 80%-CPU-budget thread allocations for JVM GC, Moonrise, Netty, and Folia."""
    plat = platform.lower()
    if cpu_cores is None:
        return {
            "cpu_cores": None,
            "budget_threads": None,
            "conc_gc_threads": None,
            "io_threads": -1,
            "worker_threads": -1,
            "region_threads": -1 if plat == "folia" else None,
            "netty_threads": 4,
        }
    cores = int(cpu_cores)
    if cores < 1 or cores > 512:
        raise ValueError(f"cpu_cores must be between 1 and 512, got {cores}.")
    budget = max(1, int(math.floor(cores * 0.8)))
    netty_threads = max(2, min(8, cores // 2)) if cores >= 2 else 2

    if plat == "folia":
        conc_gc = max(1, min(4, budget // 4)) if budget >= 4 else 1
        io_threads = max(1, min(2, budget // 4)) if budget >= 4 else 1
        worker_threads = max(1, min(4, budget // 3)) if budget >= 3 else 1
        region_threads = max(1, budget - conc_gc - io_threads - worker_threads)
        # Keep total active pools within the 80% budget whenever cores >= 4.
        while budget >= 4 and (conc_gc + io_threads + worker_threads + region_threads) > budget:
            if worker_threads > 1:
                worker_threads -= 1
            elif io_threads > 1:
                io_threads -= 1
            elif conc_gc > 1:
                conc_gc -= 1
            else:
                break
        return {
            "cpu_cores": cores,
            "budget_threads": budget,
            "conc_gc_threads": conc_gc,
            "io_threads": io_threads,
            "worker_threads": worker_threads,
            "region_threads": region_threads,
            "netty_threads": netty_threads,
        }

    # Paper / Purpur reserve 1 core for the primary server tick thread.
    conc_gc = max(1, min(4, budget // 4)) if budget >= 4 else 1
    remaining = max(1, budget - 1 - conc_gc)
    io_threads = max(1, min(2, remaining // 3)) if remaining >= 3 else 1
    worker_threads = max(1, min(4, remaining - io_threads)) if remaining > io_threads else 1
    return {
        "cpu_cores": cores,
        "budget_threads": budget,
        "conc_gc_threads": conc_gc,
        "io_threads": io_threads,
        "worker_threads": worker_threads,
        "region_threads": None,
        "netty_threads": netty_threads,
    }


def build_jvm_flags(
    platform: str,
    mc_version: str,
    ram_gb: int,
    java_version: Optional[int] = None,
    cpu_cores: Optional[int] = None,
) -> Dict[str, Any]:
    """Generate JEP 490 and JEP 519 safe JVM flags for Paper, Purpur, or Folia."""
    plat = platform.lower()
    if plat not in ("paper", "purpur", "folia"):
        raise ValueError(f"Unsupported platform: {platform!r}")
    parse_mc_version(mc_version)
    if ram_gb < 1 or ram_gb > 256:
        raise ValueError(f"ram_gb must be between 1 and 256, got {ram_gb}")

    needs_j25 = requires_java_25(mc_version)
    java_major = int(java_version) if java_version is not None else (25 if needs_j25 else 21)
    if needs_j25 and java_major < 25:
        raise ValueError(
            f"Minecraft {mc_version} requires Java 25+, cannot configure Java {java_major}."
        )

    thread_budget = compute_thread_budget(plat, cpu_cores)
    warnings: List[str] = []
    if ram_gb > 32:
        warnings.append(
            f"Heap size {ram_gb}G exceeds 32G CompressedOops threshold; object references widen to 64-bit and NUMA locality degrades. Consider sharding across <= 24G-32G backend instances."
        )

    use_zgc = plat == "folia" or ram_gb >= 16

    flags: List[str] = [f"-Xms{ram_gb}G", f"-Xmx{ram_gb}G"]

    if use_zgc:
        gc_profile = f"zgc-j{java_major}"
        flags.append("-XX:+UseZGC")
        # JEP 490 removed non-generational ZGC in Java 24/25; -XX:+ZGenerational is Java 21-23 only.
        if java_major < 24:
            flags.append("-XX:+ZGenerational")
        if java_major >= 25:
            flags.append("-XX:+UseCompactObjectHeaders")
        if thread_budget["conc_gc_threads"] is not None:
            flags.append(f"-XX:ConcGCThreads={thread_budget['conc_gc_threads']}")
        flags.extend(
            [
                "-XX:+AlwaysPreTouch",
                "-XX:+DisableExplicitGC",
                "-XX:+PerfDisableSharedMem",
                "-XX:+UseStringDeduplication",
            ]
        )
    else:
        gc_profile = f"g1gc-j{java_major}"
        if java_major >= 25:
            flags.append("-XX:+UseCompactObjectHeaders")
        large_heap = ram_gb >= 12
        flags.append("-XX:+UseG1GC")
        if thread_budget["conc_gc_threads"] is not None:
            flags.append(f"-XX:ConcGCThreads={thread_budget['conc_gc_threads']}")
        flags.extend(
            [
                "-XX:+ParallelRefProcEnabled",
                "-XX:MaxGCPauseMillis=200",
                "-XX:+UnlockExperimentalVMOptions",
                "-XX:+DisableExplicitGC",
                "-XX:+AlwaysPreTouch",
                f"-XX:G1NewSizePercent={40 if large_heap else 30}",
                f"-XX:G1MaxNewSizePercent={50 if large_heap else 40}",
                f"-XX:G1HeapRegionSize={'16M' if large_heap else '8M'}",
                f"-XX:G1ReservePercent={15 if large_heap else 20}",
                "-XX:G1HeapWastePercent=5",
                "-XX:G1MixedGCCountTarget=4",
                f"-XX:InitiatingHeapOccupancyPercent={20 if large_heap else 15}",
                "-XX:G1MixedGCLiveThresholdPercent=90",
                "-XX:G1RSetUpdatingPauseTimePercent=5",
                "-XX:SurvivorRatio=32",
                "-XX:+PerfDisableSharedMem",
                "-XX:MaxTenuringThreshold=1",
            ]
        )

    container_ram_gb = max(ram_gb + 2, math.ceil(ram_gb * 1.25))
    return {
        "platform": plat,
        "mc_version": mc_version,
        "java_major": java_major,
        "gc_profile": gc_profile,
        "ram_gb": ram_gb,
        "recommended_container_ram_gb": container_ram_gb,
        "thread_budget": thread_budget,
        "warnings": warnings,
        "flags": flags,
    }


def _render_server_properties(
    platform: str,
    mc_version: str,
    proxy: str,
    profile: str,
    max_players: int = 100,
) -> str:
    view_dist = 6 if profile == "hub" else 8
    sim_dist = 4 if profile == "hub" else 5
    compression = -1 if proxy == "velocity" else 256
    online_mode = "false" if proxy == "velocity" else "true"

    lines = [
        "# Generated by OmniServer tune-server",
        f"# Platform: {platform} | Minecraft: {mc_version} | Profile: {profile}",
        "accepts-transfers=false",
        "allow-flight=true",
        "difficulty=normal",
        "enable-command-block=false",
        "enable-rcon=false",
        "enforce-secure-profile=true",
        "gamemode=survival",
        f"max-players={max_players}",
        "max-tick-time=60000",
        "motd=OmniSMP Server",
        f"network-compression-threshold={compression}",
        f"online-mode={online_mode}",
    ]
    if supports_pause_when_empty(mc_version):
        lines.append("pause-when-empty-seconds=0")
    lines.extend(
        [
            "prevent-proxy-connections=false",
            f"simulation-distance={sim_dist}",
            "spawn-protection=0",
            "sync-chunk-writes=false",
            f"view-distance={view_dist}",
        ]
    )
    if supports_lz4_regions(mc_version):
        lines.append("region-file-compression=lz4")
    return "\n".join(lines) + "\n"


def _build_bukkit_yml(profile: str, proxy: str = "none") -> Dict[str, Any]:
    is_hub = profile == "hub"
    return {
        "settings": {
            "allow-end": not is_hub,
            "warn-on-overload": True,
            "permissions-file": "permissions.yml",
            "update-folder": "update",
            "plugin-profiling": False,
            "connection-throttle": -1 if proxy == "velocity" else 4000,
            "query-plugins": False,
            "deprecated-verbose": "default",
            "shutdown-message": "Server restarting. Please reconnect shortly.",
            "minimum-api": "none",
        },
        "spawn-limits": {
            "monsters": 0 if is_hub else 50,
            "animals": 0 if is_hub else 8,
            "water-animals": 0 if is_hub else 3,
            "water-ambient": 0 if is_hub else 5,
            "water-underground-creature": 0 if is_hub else 3,
            "axolotls": 0 if is_hub else 3,
            "ambient": 0 if is_hub else 1,
        },
        "ticks-per": {
            "animal-spawns": 400,
            "monster-spawns": 4 if profile == "skyblock" else 2,
            "water-spawns": 400,
            "water-ambient-spawns": 400,
            "water-underground-creature-spawns": 400,
            "axolotl-spawns": 400,
            "ambient-spawns": 400,
            "autosave": 6000,
        },
    }


def _build_spigot_yml(profile: str, netty_threads: int = 4) -> Dict[str, Any]:
    sim_dist = 4 if profile == "hub" else 5
    mob_spawn_range = max(2, min(sim_dist - 1, 6))
    hopper_transfer = 24 if profile == "skyblock" else 8
    hopper_check = 8 if profile == "skyblock" else 3
    hopper_amount = 3 if profile == "skyblock" else 1
    return {
        "config-version": 12,
        "settings": {
            "debug": False,
            "bungeecord": False,
            "timeout-time": 60,
            "restart-on-crash": False,
            "moved-wrongly-threshold": 0.0625,
            "moved-too-quickly-multiplier": 10.0,
            "netty-threads": netty_threads,
            "user-cache-size": 1000,
        },
        "world-settings": {
            "default": {
                "verbose": False,
                "mob-spawn-range": mob_spawn_range,
                "merge-radius": {
                    "item": 3.5,
                    "exp": 4.0,
                },
                "entity-activation-range": {
                    "animals": 16,
                    "monsters": 24,
                    "raiders": 48,
                    "misc": 8,
                    "water": 12,
                    "villagers": 16,
                    "flying-monsters": 48,
                    "tick-inactive-villagers": False,
                },
                "entity-tracking-range": {
                    "players": 48,
                    "animals": 48,
                    "monsters": 48,
                    "misc": 32,
                    "display": 64,
                    "other": 64,
                },
                "hopper-transfer": hopper_transfer,
                "hopper-check": hopper_check,
                "hopper-amount": hopper_amount,
                "max-tnt-per-tick": 100,
            }
        },
    }


def _build_paper_global_yml(
    platform: str,
    mc_version: str,
    proxy: str,
    velocity_secret: str = "",
    thread_budget: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    parsed_ver = parse_mc_version(mc_version)
    schema_version = 30 if parsed_ver[0] >= 26 else 29
    tb = thread_budget or {}
    io_threads = tb.get("io_threads", -1)
    worker_threads = tb.get("worker_threads", -1)

    cfg: Dict[str, Any] = {
        "_version": schema_version,
        "chunk-system": {
            "gen-parallelism": "default",
            "io-threads": io_threads,
            "worker-threads": worker_threads,
        },
        "console": {
            "enable-brigadier-completions": True,
            "enable-brigadier-highlighting": True,
        },
        "misc": {
            "max-joins-per-tick": 5,
            "region-file-cache-size": 256,
        },
        "proxies": {
            "velocity": {
                "enabled": proxy == "velocity",
                "online-mode": True,
                "secret": velocity_secret if proxy == "velocity" else "",
            }
        },
        "watchdog": {
            "early-warning-delay": 10000,
            "early-warning-every": 5000,
        },
    }
    if platform == "folia":
        cfg["threaded-regions"] = {
            "threads": tb.get("region_threads", -1) if tb.get("region_threads") is not None else -1,
        }
    return cfg


def _build_paper_world_defaults_yml(profile: str) -> Dict[str, Any]:
    return {
        "_version": 31,
        "chunks": {
            "auto-save-interval": "default",
            "delay-chunk-unloads-by": "10s",
            "max-auto-save-chunks-per-tick": 8,
            "prevent-moving-into-unloaded-chunks": True,
        },
        "collisions": {
            "fix-climbing-bypassing-cramming-rule": True,
            "max-entity-collisions": 2,
        },
        "entities": {
            "armor-stands": {
                "do-collision-entity-lookups": False,
                "tick": False if profile == "hub" else True,
            },
            "behavior": {
                "tick-rates": {
                    "behavior": {
                        "villager": {
                            "validatenearbypoi": 120,
                            "acquirepoi": 120,
                        }
                    },
                    "sensor": {
                        "villager": {
                            "secondarypoisensor": 80,
                            "nearestbedsensor": 80,
                        }
                    },
                }
            },
            "spawning": {
                "alt-item-despawn-rate": {
                    "enabled": True,
                    "items": {
                        "cobblestone": 300,
                        "netherrack": 300,
                        "rotten_flesh": 300,
                        "arrow": 300,
                    },
                },
                "despawn-ranges": {
                    "monster": {"hard": 96, "soft": 28},
                    "creature": {"hard": 96, "soft": 28},
                    "ambient": {"hard": 64, "soft": 24},
                    "water_creature": {"hard": 64, "soft": 24},
                },
                "per-player-mob-spawns": True,
            },
        },
        "hopper": {
            "cooldown-when-full": True,
            "disable-move-event": False,
            "ignore-occluding-blocks": True,
        },
        "misc": {
            "redstone-implementation": "ALTERNATE_CURRENT",
            "update-pathfinding-on-block-update": False,
        },
    }


def _build_purpur_yml(proxy: str = "none") -> Dict[str, Any]:
    return {
        "config-version": 40,
        "verbose": False,
        "settings": {
            "use-alternate-keepalive": False if proxy == "velocity" else True,
            "lagging-threshold": 19.0,
        },
        "world-settings": {
            "default": {
                "mobs": {
                    "villager": {
                        "lobotomize": {
                            "enabled": True,
                            "check-interval": 100,
                        }
                    }
                }
            }
        },
    }


def _deep_merge_dicts(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(base)
    for key, val in override.items():
        if key in merged and isinstance(merged[key], dict) and isinstance(val, dict):
            merged[key] = _deep_merge_dicts(merged[key], val)
        else:
            merged[key] = val
    return merged


def _merge_server_properties(existing_text: str, new_text: str) -> str:
    new_kv: Dict[str, str] = {}
    new_comments: List[str] = []
    for line in new_text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            new_comments.append(line)
            continue
        if "=" in line:
            k, v = line.split("=", 1)
            new_kv[k.strip()] = v

    out_lines: List[str] = []
    seen_keys: set[str] = set()
    for line in existing_text.splitlines():
        if not line.strip() or line.lstrip().startswith("#") or "=" not in line:
            out_lines.append(line)
            continue
        k, _ = line.split("=", 1)
        ks = k.strip()
        if ks in new_kv:
            out_lines.append(f"{ks}={new_kv[ks]}")
            seen_keys.add(ks)
        else:
            out_lines.append(line)
    for k, v in new_kv.items():
        if k not in seen_keys:
            out_lines.append(f"{k}={v}")
    return "\n".join(out_lines) + "\n"


def _render_start_sh(jvm_info: Dict[str, Any], proxy: str = "none") -> str:
    plat = jvm_info["platform"]
    mc_ver = jvm_info["mc_version"]
    java_major = jvm_info["java_major"]
    gc_profile = jvm_info["gc_profile"]
    flags_joined = " \\\n  ".join(jvm_info["flags"])

    proxy_note = (
        "# Velocity modern forwarding enabled; copy ./forwarding.secret to your Velocity proxy.\n"
        if proxy == "velocity"
        else ""
    )

    return (
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n\n"
        f"# Platform: {plat} | Minecraft: {mc_ver} | Java: {java_major}+ | Profile: {gc_profile}\n"
        f"# Recommended container memory limit: >= {jvm_info['recommended_container_ram_gb']}G\n"
        f"{proxy_note}"
        f'SERVER_JAR="${{SERVER_JAR:-{plat}-{mc_ver}.jar}}"\n'
        'JAVA_BIN="${JAVA_BIN:-java}"\n\n'
        'exec "${JAVA_BIN}" \\\n'
        f"  {flags_joined} \\\n"
        '  -jar "${SERVER_JAR}" --nogui "$@"\n'
    )


def tune_server(
    platform: str,
    mc_version: str,
    ram_gb: int,
    out_dir: Path,
    proxy: str = "none",
    profile: str = "smp",
    java_version: Optional[int] = None,
    cpu_cores: Optional[int] = None,
    max_players: int = 100,
    velocity_secret: Optional[str] = None,
    merge: bool = False,
) -> Dict[str, Any]:
    """Generate production-tuned server configs and startup script."""
    plat = platform.lower()
    if plat not in ("paper", "purpur", "folia"):
        raise ValueError(f"Unsupported platform: {platform!r}")
    if proxy not in ("none", "velocity"):
        raise ValueError(f"Unsupported proxy mode: {proxy!r}")
    if profile not in ("smp", "skyblock", "hub"):
        raise ValueError(f"Unsupported profile: {profile!r}")
    if max_players < 1:
        raise ValueError(f"max_players must be >= 1, got {max_players}")

    if velocity_secret is not None:
        cleaned_secret = velocity_secret.strip()
        if not cleaned_secret or "${" in cleaned_secret or any(ch.isspace() for ch in cleaned_secret):
            raise ValueError(
                "velocity_secret must be a non-empty literal secret with no whitespace or '${...}' placeholders."
            )
    else:
        cleaned_secret = None

    # Validate all JVM, MC version, RAM, and CPU inputs BEFORE creating output directories.
    jvm_info = build_jvm_flags(
        plat,
        mc_version,
        ram_gb,
        java_version=java_version,
        cpu_cores=cpu_cores,
    )
    thread_budget = jvm_info["thread_budget"]

    resolved_secret = ""
    secret_source: Optional[str] = None
    secret_path: Optional[Path] = None
    if proxy == "velocity":
        existing_secret_file = out_dir / "forwarding.secret"
        if cleaned_secret is not None:
            resolved_secret = cleaned_secret
            secret_source = "explicit"
        elif merge and existing_secret_file.is_file():
            existing_val = existing_secret_file.read_text(encoding="utf-8").strip()
            if existing_val and "${" not in existing_val:
                resolved_secret = existing_val
                secret_source = "preserved"
            else:
                resolved_secret = secrets.token_hex(16)
                secret_source = "generated"
        else:
            resolved_secret = secrets.token_hex(16)
            secret_source = "generated"

    out_dir.mkdir(parents=True, exist_ok=True)
    config_dir = out_dir / "config"
    config_dir.mkdir(parents=True, exist_ok=True)

    written_files: List[str] = []

    if proxy == "velocity":
        secret_path = out_dir / "forwarding.secret"
        secret_path.write_text(resolved_secret + "\n", encoding="utf-8")
        secret_path.chmod(0o600)
        written_files.append(str(secret_path))

    props_path = out_dir / "server.properties"
    rendered_props = _render_server_properties(plat, mc_version, proxy, profile, max_players=max_players)
    if merge and props_path.is_file():
        rendered_props = _merge_server_properties(props_path.read_text(encoding="utf-8"), rendered_props)
    props_path.write_text(rendered_props, encoding="utf-8")
    written_files.append(str(props_path))

    yaml_targets: List[Tuple[Path, Dict[str, Any]]] = [
        (out_dir / "bukkit.yml", _build_bukkit_yml(profile, proxy=proxy)),
        (out_dir / "spigot.yml", _build_spigot_yml(profile, netty_threads=thread_budget["netty_threads"])),
        (
            config_dir / "paper-global.yml",
            _build_paper_global_yml(
                plat,
                mc_version,
                proxy,
                velocity_secret=resolved_secret,
                thread_budget=thread_budget,
            ),
        ),
        (config_dir / "paper-world-defaults.yml", _build_paper_world_defaults_yml(profile)),
    ]
    if plat == "purpur":
        yaml_targets.append((out_dir / "purpur.yml", _build_purpur_yml(proxy=proxy)))

    for y_path, y_data in yaml_targets:
        final_data = y_data
        if merge and y_path.is_file():
            existing_yaml = yaml.safe_load(y_path.read_text(encoding="utf-8"))
            if isinstance(existing_yaml, dict):
                final_data = _deep_merge_dicts(existing_yaml, y_data)
        dumped = yaml.safe_dump(final_data, sort_keys=False, default_flow_style=False)
        # Verify round-trip parse before committing to disk.
        parsed = yaml.safe_load(dumped)
        if not isinstance(parsed, dict):
            raise RuntimeError(f"YAML validation failed for {y_path}")
        y_path.write_text(dumped, encoding="utf-8")
        written_files.append(str(y_path))

    start_path = out_dir / "start.sh"
    start_path.write_text(_render_start_sh(jvm_info, proxy=proxy), encoding="utf-8")
    current_mode = start_path.stat().st_mode
    start_path.chmod(current_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    written_files.append(str(start_path))

    return {
        "out_dir": str(out_dir),
        "platform": plat,
        "mc_version": mc_version,
        "proxy": proxy,
        "profile": profile,
        "max_players": max_players,
        "merge_mode": merge,
        "velocity_secret_source": secret_source,
        "velocity_secret_file": str(secret_path) if secret_path is not None else None,
        "warnings": jvm_info["warnings"],
        "jvm": jvm_info,
        "files_written": written_files,
    }


# ---------------------------------------------------------------------------
# Live Multi-Source Dependency Resolver (Fill v3, Purpur, Modrinth, Hangar, GitHub)
# ---------------------------------------------------------------------------


def _http_get_with_retry(
    client: httpx.Client,
    url: str,
    params: Optional[Dict[str, Any]] = None,
    retries: int = 2,
    backoff_base: float = 0.4,
) -> httpx.Response:
    last_exc: Optional[Exception] = None
    for attempt in range(retries + 1):
        try:
            resp = client.get(url, params=params)
            if resp.status_code in (429, 502, 503, 504) and attempt < retries:
                time.sleep(backoff_base * (2**attempt))
                continue
            return resp
        except httpx.HTTPError as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(backoff_base * (2**attempt))
                continue
            raise
    if last_exc is not None:
        raise last_exc
    raise RuntimeError(f"HTTP GET failed unexpectedly for {url}")


def verify_file_checksum(path: Path, expected_hashes: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Compute SHA-256 and SHA-512 for a file and verify against expected provider hashes."""
    if not path.is_file():
        raise FileNotFoundError(f"Artifact file does not exist: {path}")

    h_sha256 = hashlib.sha256()
    h_sha512 = hashlib.sha512()
    h_sha1 = hashlib.sha1()
    h_md5 = hashlib.md5()
    with path.open("rb") as fp:
        while True:
            chunk = fp.read(65536)
            if not chunk:
                break
            h_sha256.update(chunk)
            h_sha512.update(chunk)
            h_sha1.update(chunk)
            h_md5.update(chunk)

    actual = {
        "sha256": h_sha256.hexdigest(),
        "sha512": h_sha512.hexdigest(),
        "sha1": h_sha1.hexdigest(),
        "md5": h_md5.hexdigest(),
    }

    checked: Dict[str, bool] = {}
    mismatches: List[str] = []
    for algo, expected in (expected_hashes or {}).items():
        if not expected:
            continue
        norm_algo = algo.strip().lower().replace("-", "")
        exp_clean = str(expected).strip().lower()
        if ":" in exp_clean:
            prefix, digest = exp_clean.split(":", 1)
            if prefix in actual:
                norm_algo = prefix
                exp_clean = digest
        if norm_algo in actual:
            ok = actual[norm_algo] == exp_clean
            checked[norm_algo] = ok
            if not ok:
                mismatches.append(f"{norm_algo}: expected {exp_clean}, got {actual[norm_algo]}")

    return {
        "file": str(path),
        "size_bytes": path.stat().st_size,
        "computed": {"sha256": actual["sha256"], "sha512": actual["sha512"]},
        "checked_algorithms": checked,
        "verified": len(mismatches) == 0,
        "mismatches": mismatches,
    }


def _resolve_engine_live(
    platform: str,
    mc_version: str,
    client: httpx.Client,
    ram_gb: int = 4,
) -> Dict[str, Any]:
    plat = platform.lower()
    parse_mc_version(mc_version)
    if plat in ("paper", "folia"):
        ver_url = f"{FILL_V3_BASE}/projects/{plat}/versions/{mc_version}"
        ver_resp = _http_get_with_retry(client, ver_url)
        ver_resp.raise_for_status()
        ver_data = ver_resp.json()

        build_url = f"{FILL_V3_BASE}/projects/{plat}/versions/{mc_version}/builds/latest"
        build_resp = _http_get_with_retry(client, build_url)
        build_resp.raise_for_status()
        build_data = build_resp.json()

        dl = build_data.get("downloads", {}).get("server:default")
        if not dl:
            raise RuntimeError(f"Fill v3 response for {plat} {mc_version} missing downloads['server:default'].")

        version_block = ver_data.get("version", {})
        java_block = version_block.get("java", {})
        min_java = int(java_block.get("version", {}).get("minimum", 25 if requires_java_25(mc_version) else 21))
        upstream_flags = list(java_block.get("flags", {}).get("recommended", []))
        local_jvm = build_jvm_flags(plat, mc_version, ram_gb=ram_gb, java_version=min_java)

        return {
            "provider": "papermc-fill-v3",
            "platform": plat,
            "mc_version": mc_version,
            "support_status": version_block.get("support", {}).get("status", "UNKNOWN"),
            "build_id": build_data.get("id"),
            "channel": build_data.get("channel"),
            "build_time": build_data.get("time"),
            "filename": dl["name"],
            "size_bytes": dl["size"],
            "url": dl["url"],
            "checksums": dict(dl.get("checksums", {})),
            "min_java": min_java,
            "upstream_recommended_flags": upstream_flags,
            "tuned_jvm_flags": local_jvm["flags"],
            "gc_profile": local_jvm["gc_profile"],
        }

    if plat == "purpur":
        latest_url = f"{PURPUR_V2_BASE}/purpur/{mc_version}/latest"
        resp = _http_get_with_retry(client, latest_url)
        resp.raise_for_status()
        data = resp.json()
        build_id = str(data["build"])
        if data.get("result") is not None and str(data.get("result")).upper() != "SUCCESS":
            ver_resp = _http_get_with_retry(client, f"{PURPUR_V2_BASE}/purpur/{mc_version}")
            ver_resp.raise_for_status()
            all_builds = ver_resp.json().get("builds", {}).get("all", [])
            found = False
            for cand in reversed(all_builds):
                b_resp = _http_get_with_retry(client, f"{PURPUR_V2_BASE}/purpur/{mc_version}/{cand}")
                if b_resp.status_code == 200:
                    b_data = b_resp.json()
                    if str(b_data.get("result", "")).upper() == "SUCCESS":
                        data = b_data
                        build_id = str(b_data["build"])
                        found = True
                        break
            if not found:
                raise RuntimeError(f"No successful Purpur build found for Minecraft {mc_version}.")
        min_java = 25 if requires_java_25(mc_version) else 21
        local_jvm = build_jvm_flags(plat, mc_version, ram_gb=ram_gb, java_version=min_java)
        checksums = {k: str(v) for k, v in {"md5": data.get("md5")}.items() if v}
        return {
            "provider": "purpur-v2",
            "platform": plat,
            "mc_version": mc_version,
            "build_id": build_id,
            "channel": "STABLE",
            "filename": f"purpur-{mc_version}-{build_id}.jar",
            "url": f"{PURPUR_V2_BASE}/purpur/{mc_version}/{build_id}/download",
            "checksums": checksums,
            "min_java": min_java,
            "upstream_recommended_flags": [],
            "tuned_jvm_flags": local_jvm["flags"],
            "gc_profile": local_jvm["gc_profile"],
        }

    raise ValueError(f"Unsupported platform for resolve-deps: {platform!r}")


def _resolve_modrinth_plugin_live(
    plugin_name: str,
    platform: str,
    mc_version: str,
    client: httpx.Client,
) -> Dict[str, Any]:
    slug = MODRINTH_SLUG_ALIASES.get(plugin_name.strip().lower(), plugin_name.strip().lower())
    plat = platform.lower()
    loaders = ["folia"] if plat == "folia" else (["purpur", "paper"] if plat == "purpur" else ["paper"])

    endpoint = f"{MODRINTH_V2_BASE}/project/{slug}/version"
    try:
        resp = _http_get_with_retry(
            client,
            endpoint,
            params={
                "loaders": json.dumps(loaders),
                "game_versions": json.dumps([mc_version]),
            },
        )
    except httpx.HTTPError as exc:
        return {
            "name": plugin_name,
            "slug": slug,
            "provider": "modrinth",
            "resolved": False,
            "exact_mc_match": False,
            "error": f"Modrinth request failed: {exc}",
        }

    if resp.status_code == 404:
        return {
            "name": plugin_name,
            "slug": slug,
            "provider": "modrinth",
            "resolved": False,
            "exact_mc_match": False,
            "http_status": 404,
            "error": f"Modrinth project '{slug}' not found (HTTP 404).",
        }
    if resp.status_code >= 400:
        return {
            "name": plugin_name,
            "slug": slug,
            "provider": "modrinth",
            "resolved": False,
            "exact_mc_match": False,
            "http_status": resp.status_code,
            "error": f"Modrinth returned HTTP {resp.status_code} for '{slug}'.",
        }

    versions = resp.json()
    exact_mc_match = True

    if not versions:
        exact_mc_match = False
        try:
            fallback_resp = _http_get_with_retry(client, endpoint, params={"loaders": json.dumps(loaders)})
            if fallback_resp.status_code == 200:
                versions = fallback_resp.json()
            else:
                versions = []
        except httpx.HTTPError:
            versions = []

    if not versions:
        return {
            "name": plugin_name,
            "slug": slug,
            "provider": "modrinth",
            "resolved": False,
            "exact_mc_match": False,
            "error": f"No Modrinth version found for loaders={loaders} mc={mc_version}",
        }

    # Prefer release > beta > alpha among matching newest builds.
    type_rank = {"release": 0, "beta": 1, "alpha": 2}
    chosen = min(versions, key=lambda item: (type_rank.get(item.get("version_type", "alpha"), 3), versions.index(item)))
    files = chosen.get("files", [])
    primary = next((f for f in files if f.get("primary")), files[0] if files else None)
    if primary is None:
        return {
            "name": plugin_name,
            "slug": slug,
            "provider": "modrinth",
            "resolved": False,
            "exact_mc_match": exact_mc_match,
            "error": "Matched Modrinth version has no downloadable files.",
        }

    required_deps = [
        dep.get("project_id")
        for dep in chosen.get("dependencies", [])
        if dep.get("dependency_type") == "required" and dep.get("project_id")
    ]

    return {
        "name": plugin_name,
        "slug": slug,
        "provider": "modrinth",
        "resolved": True,
        "exact_mc_match": exact_mc_match,
        "project_id": chosen.get("project_id"),
        "version_id": chosen.get("id"),
        "version_number": chosen.get("version_number"),
        "version_type": chosen.get("version_type"),
        "date_published": chosen.get("date_published"),
        "loaders": chosen.get("loaders", []),
        "folia_compatible": "folia" in chosen.get("loaders", []),
        "game_versions_count": len(chosen.get("game_versions", [])),
        "latest_supported_mc": chosen["game_versions"][-1] if chosen.get("game_versions") else None,
        "filename": primary["filename"],
        "size_bytes": primary.get("size"),
        "url": primary["url"],
        "hashes": dict(primary.get("hashes", {})),
        "required_dependencies": required_deps,
    }


def _resolve_hangar_plugin_live(
    plugin_name: str,
    platform: str,
    mc_version: str,
    client: httpx.Client,
) -> Dict[str, Any]:
    slug = plugin_name.strip()
    url = f"{HANGAR_V1_BASE}/projects/{slug}/versions"
    try:
        resp = _http_get_with_retry(client, url, params={"limit": 10, "platform": "PAPER"})
    except httpx.HTTPError as exc:
        return {
            "name": plugin_name,
            "slug": slug.lower(),
            "provider": "hangar",
            "resolved": False,
            "error": f"Hangar request failed: {exc}",
        }
    if resp.status_code != 200:
        return {
            "name": plugin_name,
            "slug": slug.lower(),
            "provider": "hangar",
            "resolved": False,
            "http_status": resp.status_code,
            "error": f"Hangar project '{slug}' not found (HTTP {resp.status_code}).",
        }
    data = resp.json()
    results = data.get("result", []) if isinstance(data, dict) else []
    for ver in results:
        downloads = ver.get("downloads", {})
        paper_dl = downloads.get("PAPER")
        if not isinstance(paper_dl, dict):
            continue
        dl_url = paper_dl.get("downloadUrl") or paper_dl.get("externalUrl")
        file_info = paper_dl.get("fileInfo") or {}
        if not dl_url:
            continue
        hashes: Dict[str, str] = {}
        if file_info.get("sha256Hash"):
            hashes["sha256"] = str(file_info["sha256Hash"])
        plat_deps = ver.get("platformDependencies", {}).get("PAPER", [])
        # Hangar queries PAPER artifacts; never infer Folia compatibility from caller platform alone.
        has_folia_platform = "FOLIA" in downloads or "FOLIA" in (ver.get("platformDependencies") or {})
        return {
            "name": plugin_name,
            "slug": slug.lower(),
            "provider": "hangar",
            "resolved": True,
            "exact_mc_match": mc_version in plat_deps,
            "version_number": ver.get("name"),
            "date_published": ver.get("createdAt"),
            "loaders": ["paper"],
            "folia_compatible": bool(has_folia_platform),
            "filename": file_info.get("name") or f"{slug}-{ver.get('name', 'latest')}.jar",
            "size_bytes": file_info.get("sizeBytes"),
            "url": dl_url,
            "hashes": hashes,
            "required_dependencies": [],
        }
    return {
        "name": plugin_name,
        "slug": slug.lower(),
        "provider": "hangar",
        "resolved": False,
        "error": f"Hangar project '{slug}' has no downloadable PAPER versions.",
    }


def _resolve_github_plugin_live(
    plugin_name: str,
    platform: str,
    mc_version: str,
    client: httpx.Client,
) -> Dict[str, Any]:
    raw = plugin_name.strip()
    if raw.lower().startswith("github:"):
        repo = raw.split(":", 1)[1].strip()
    else:
        repo = GITHUB_PLUGIN_REPOS.get(raw.lower(), "")
    if not repo or "/" not in repo:
        return {
            "name": plugin_name,
            "slug": raw.lower(),
            "provider": "github",
            "resolved": False,
            "error": f"No GitHub repository mapping for '{plugin_name}'.",
        }
    url = f"{GITHUB_API_BASE}/repos/{repo}/releases/latest"
    try:
        resp = _http_get_with_retry(client, url)
    except httpx.HTTPError as exc:
        return {
            "name": plugin_name,
            "slug": raw.lower(),
            "provider": "github",
            "resolved": False,
            "error": f"GitHub request failed for {repo}: {exc}",
        }
    if resp.status_code != 200:
        return {
            "name": plugin_name,
            "slug": raw.lower(),
            "provider": "github",
            "resolved": False,
            "http_status": resp.status_code,
            "error": f"GitHub releases lookup for '{repo}' returned HTTP {resp.status_code}.",
        }
    rel = resp.json()
    assets = rel.get("assets", []) if isinstance(rel, dict) else []
    jar_assets = [a for a in assets if str(a.get("name", "")).lower().endswith(".jar")]
    primary = next(
        (a for a in jar_assets if "sources" not in str(a.get("name", "")).lower() and "javadoc" not in str(a.get("name", "")).lower()),
        jar_assets[0] if jar_assets else None,
    )
    if primary is None:
        return {
            "name": plugin_name,
            "slug": raw.lower(),
            "provider": "github",
            "resolved": False,
            "error": f"Latest GitHub release for '{repo}' contains no JAR assets.",
        }
    hashes: Dict[str, str] = {}
    digest = primary.get("digest")
    if isinstance(digest, str) and ":" in digest:
        algo, val = digest.split(":", 1)
        hashes[algo.lower()] = val.lower()
    return {
        "name": plugin_name,
        "slug": raw.lower(),
        "provider": "github",
        "repo": repo,
        "resolved": True,
        "exact_mc_match": False,
        "version_number": rel.get("tag_name") or rel.get("name"),
        "date_published": rel.get("published_at"),
        "loaders": [platform.lower()],
        "folia_compatible": False,
        "filename": primary["name"],
        "size_bytes": primary.get("size"),
        "url": primary["browser_download_url"],
        "hashes": hashes,
        "required_dependencies": [],
    }


def _resolve_plugin_multi_source(
    plugin_name: str,
    platform: str,
    mc_version: str,
    client: httpx.Client,
) -> Dict[str, Any]:
    attempted: List[str] = []
    errors: List[str] = []

    if plugin_name.strip().lower().startswith("github:"):
        attempted.append("github")
        gh = _resolve_github_plugin_live(plugin_name, platform, mc_version, client)
        gh["attempted_providers"] = attempted
        return gh

    attempted.append("modrinth")
    modrinth = _resolve_modrinth_plugin_live(plugin_name, platform, mc_version, client)
    if modrinth.get("resolved"):
        modrinth["attempted_providers"] = attempted
        return modrinth
    if modrinth.get("error"):
        errors.append(modrinth["error"])

    attempted.append("hangar")
    hangar = _resolve_hangar_plugin_live(plugin_name, platform, mc_version, client)
    if hangar.get("resolved"):
        hangar["attempted_providers"] = attempted
        return hangar
    if hangar.get("error"):
        errors.append(hangar["error"])

    if plugin_name.strip().lower() in GITHUB_PLUGIN_REPOS:
        attempted.append("github")
        gh = _resolve_github_plugin_live(plugin_name, platform, mc_version, client)
        if gh.get("resolved"):
            gh["attempted_providers"] = attempted
            return gh
        if gh.get("error"):
            errors.append(gh["error"])

    return {
        "name": plugin_name,
        "slug": MODRINTH_SLUG_ALIASES.get(plugin_name.strip().lower(), plugin_name.strip().lower()),
        "provider": None,
        "resolved": False,
        "exact_mc_match": False,
        "attempted_providers": attempted,
        "error": " | ".join(errors) if errors else f"Unable to resolve '{plugin_name}' across {attempted}.",
    }


def _safe_artifact_filename(filename: str) -> str:
    cleaned = str(filename).strip()
    safe_name = Path(cleaned).name
    if not safe_name or safe_name in (".", "..") or safe_name != cleaned or "/" in cleaned or "\\" in cleaned:
        raise ValueError(f"Unsafe artifact filename rejected: {filename!r}")
    return safe_name


def _download_and_verify_artifact(
    client: httpx.Client,
    url: str,
    dest_path: Path,
    expected_hashes: Optional[Dict[str, str]] = None,
    expected_size: Optional[int] = None,
    require_checksum: bool = False,
) -> Dict[str, Any]:
    _safe_artifact_filename(dest_path.name)
    dest_path.parent.mkdir(parents=True, exist_ok=True)

    # Idempotent cache hit when an existing file passes expected size and checksum verification.
    if dest_path.is_file() and expected_hashes:
        size_ok = expected_size is None or expected_size <= 0 or dest_path.stat().st_size == expected_size
        if size_ok:
            existing_check = verify_file_checksum(dest_path, expected_hashes)
            if existing_check["verified"] and len(existing_check["checked_algorithms"]) >= 1:
                existing_check["file"] = str(dest_path)
                existing_check["cached"] = True
                return existing_check

    tmp_path = dest_path.with_name(f"{dest_path.name}.part.{os.getpid()}")
    try:
        with client.stream("GET", url) as resp:
            resp.raise_for_status()
            with tmp_path.open("wb") as fp:
                for chunk in resp.iter_bytes(chunk_size=65536):
                    fp.write(chunk)
        if expected_size is not None and expected_size > 0:
            actual_size = tmp_path.stat().st_size
            if actual_size != expected_size:
                tmp_path.unlink(missing_ok=True)
                raise ValueError(
                    f"Size mismatch for {dest_path.name}: expected {expected_size} bytes, got {actual_size}."
                )
        check = verify_file_checksum(tmp_path, expected_hashes)
        if require_checksum and len(check["checked_algorithms"]) == 0:
            tmp_path.unlink(missing_ok=True)
            raise ValueError(
                f"Missing expected checksum for {dest_path.name}; fail-closed verification rejected download."
            )
        if not check["verified"]:
            tmp_path.unlink(missing_ok=True)
            raise ValueError(f"Checksum mismatch for {dest_path.name}: {'; '.join(check['mismatches'])}")
        tmp_path.replace(dest_path)
        check["file"] = str(dest_path)
        check["cached"] = False
        return check
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def write_deps_lockfile(result: Dict[str, Any], lockfile_path: Path) -> Path:
    """Write a deterministic omni-lock.json lockfile with engine and plugin hashes."""
    lockfile_path.parent.mkdir(parents=True, exist_ok=True)
    engine = result.get("engine") or {}
    locked_plugins = []
    for p in sorted(result.get("plugins", []), key=lambda item: str(item.get("name", "")).lower()):
        locked_plugins.append(
            {
                "name": p.get("name"),
                "slug": p.get("slug"),
                "provider": p.get("provider"),
                "resolved": bool(p.get("resolved")),
                "version_number": p.get("version_number"),
                "filename": p.get("filename"),
                "url": p.get("url"),
                "hashes": dict(sorted((p.get("hashes") or {}).items())),
                "checksum_verified": p.get("checksum_verified"),
            }
        )
    lock_doc = {
        "schema_version": "1.2",
        "platform": result.get("platform"),
        "mc_version": result.get("mc_version"),
        "engine": {
            "provider": engine.get("provider"),
            "build_id": engine.get("build_id"),
            "channel": engine.get("channel"),
            "filename": engine.get("filename"),
            "size_bytes": engine.get("size_bytes"),
            "url": engine.get("url"),
            "checksums": dict(sorted((engine.get("checksums") or {}).items())),
            "checksum_verified": engine.get("checksum_verified"),
            "min_java": engine.get("min_java"),
        },
        "plugins": locked_plugins,
    }
    lockfile_path.write_text(json.dumps(lock_doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return lockfile_path


def resolve_deps(
    mc_version: str,
    platform: str = "paper",
    plugins: Sequence[str] = DEFAULT_MODRINTH_PLUGINS,
    ram_gb: int = 4,
    timeout: float = 20.0,
    download_dir: Optional[Path] = None,
    lockfile_path: Optional[Path] = None,
    include_engine: bool = False,
    engine_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Query PaperMC Fill v3 / Purpur v2 and Modrinth/Hangar/GitHub for live artifacts and hashes."""
    if include_engine and download_dir is None:
        raise ValueError("--include-engine requires --download <dir>.")

    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    with httpx.Client(headers=headers, timeout=timeout, follow_redirects=True) as client:
        engine = _resolve_engine_live(platform, mc_version, client, ram_gb=ram_gb)

        if len(plugins) > 1:
            with ThreadPoolExecutor(max_workers=min(6, len(plugins))) as pool:
                futures = [
                    pool.submit(_resolve_plugin_multi_source, plugin, platform, mc_version, client)
                    for plugin in plugins
                ]
                resolved_plugins = [fut.result() for fut in futures]
        else:
            resolved_plugins = [
                _resolve_plugin_multi_source(plugin, platform, mc_version, client)
                for plugin in plugins
            ]

        downloads_summary: List[Dict[str, Any]] = []
        downloads_failed = 0
        engine_downloaded = False
        if download_dir is not None:
            dl_root = Path(download_dir)
            dl_root.mkdir(parents=True, exist_ok=True)
            for item in resolved_plugins:
                if not item.get("resolved") or not item.get("url") or not item.get("filename"):
                    continue
                try:
                    safe_name = _safe_artifact_filename(str(item["filename"]))
                    dest = dl_root / safe_name
                    ver = _download_and_verify_artifact(
                        client,
                        str(item["url"]),
                        dest,
                        expected_hashes=item.get("hashes"),
                    )
                    item["downloaded_to"] = str(dest)
                    item["checksum_verified"] = ver["verified"]
                    item["cached"] = ver["cached"]
                    merged_hashes = dict(item.get("hashes") or {})
                    merged_hashes.setdefault("sha256", ver["computed"]["sha256"])
                    merged_hashes.setdefault("sha512", ver["computed"]["sha512"])
                    item["hashes"] = merged_hashes
                    downloads_summary.append(ver)
                except Exception as exc:
                    downloads_failed += 1
                    item["checksum_verified"] = False
                    item["download_error"] = str(exc)

            if include_engine:
                if engine_dir is not None:
                    eng_root = Path(engine_dir)
                elif dl_root.name.lower() == "plugins":
                    eng_root = dl_root.parent
                else:
                    eng_root = dl_root
                eng_root.mkdir(parents=True, exist_ok=True)
                try:
                    eng_url = str(engine.get("url") or "")
                    eng_name = _safe_artifact_filename(str(engine.get("filename") or ""))
                    if not eng_url:
                        raise ValueError("Resolved engine metadata is missing a download URL.")
                    eng_dest = eng_root / eng_name
                    eng_ver = _download_and_verify_artifact(
                        client,
                        eng_url,
                        eng_dest,
                        expected_hashes=engine.get("checksums"),
                        expected_size=engine.get("size_bytes"),
                        require_checksum=True,
                    )
                    engine["downloaded_to"] = str(eng_dest)
                    engine["checksum_verified"] = True
                    engine["cached"] = eng_ver["cached"]
                    engine["verification_algorithms"] = list(eng_ver["checked_algorithms"].keys())
                    engine["size_bytes"] = eng_ver["size_bytes"]
                    merged_eng_hashes = dict(engine.get("checksums") or {})
                    merged_eng_hashes.setdefault("sha256", eng_ver["computed"]["sha256"])
                    merged_eng_hashes.setdefault("sha512", eng_ver["computed"]["sha512"])
                    engine["checksums"] = merged_eng_hashes
                    engine_downloaded = True
                    downloads_summary.append(eng_ver)
                except Exception as exc:
                    downloads_failed += 1
                    engine["checksum_verified"] = False
                    engine["download_error"] = str(exc)
                    engine_downloaded = False

    resolved_count = sum(1 for item in resolved_plugins if item.get("resolved"))
    engine_resolved = bool(engine.get("url") and engine.get("filename"))
    metadata_all_resolved = (resolved_count == len(plugins)) and engine_resolved
    if download_dir is not None:
        downloads_attempted = len(downloads_summary) + downloads_failed
        all_downloads_verified = (
            downloads_failed == 0
            and (not include_engine or engine.get("checksum_verified") is True)
        )
    else:
        downloads_attempted = 0
        all_downloads_verified = True
    all_resolved = metadata_all_resolved and all_downloads_verified

    result: Dict[str, Any] = {
        "resolved_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "platform": platform.lower(),
        "mc_version": mc_version,
        "engine": engine,
        "plugins": resolved_plugins,
        "summary": {
            "plugins_requested": len(plugins),
            "plugins_resolved": resolved_count,
            "plugins_unresolved": len(plugins) - resolved_count,
            "engine_resolved": engine_resolved,
            "metadata_all_resolved": metadata_all_resolved,
            "all_resolved": all_resolved,
            "engine_downloaded": engine_downloaded,
            "engine_checksum_verified": engine.get("checksum_verified") if include_engine else None,
            "min_java": engine["min_java"],
            "gc_profile": engine["gc_profile"],
            "downloads_attempted": downloads_attempted,
            "downloads_completed": len(downloads_summary) if download_dir is not None else 0,
            "downloads_failed": downloads_failed,
            "all_downloads_verified": all_downloads_verified,
        },
    }
    if lockfile_path is not None:
        lf = write_deps_lockfile(result, Path(lockfile_path))
        result["lockfile"] = str(lf)
    return result


# ---------------------------------------------------------------------------
# Litematica (.litematic) Spanning 64-Bit Codec, Builder & Verifier
# ---------------------------------------------------------------------------


def _parse_blockstate_str(state: str) -> Tuple[str, Dict[str, str]]:
    if "[" not in state or not state.endswith("]"):
        return state, {}
    name, raw_props = state.split("[", 1)
    raw_props = raw_props[:-1]
    props: Dict[str, str] = {}
    for pair in raw_props.split(","):
        if "=" in pair:
            k, v = pair.split("=", 1)
            props[k.strip()] = v.strip()
    return name.strip(), props


def _format_litematic_palette_entry(entry: Compound) -> str:
    name = str(entry.get("Name", "minecraft:air"))
    props = entry.get("Properties")
    if isinstance(props, Compound) and len(props) > 0:
        formatted = ",".join(f"{k}={props[k]}" for k in sorted(props.keys()))
        return f"{name}[{formatted}]"
    return name


def litematic_bits_per_entry(palette_size: int) -> int:
    if palette_size <= 1:
        return 2
    return max(2, (palette_size - 1).bit_length())


def encode_litematic_block_states(
    indices: Sequence[int] | np.ndarray,
    palette_size: int,
    as_numpy: bool = False,
) -> List[int] | np.ndarray:
    """Pack block palette indices into Litematica spanning 64-bit signed longs via GCD-period NumPy SIMD."""
    if palette_size <= 0:
        raise ValueError(f"palette_size must be positive, got {palette_size}.")
    arr = np.asarray(indices, dtype=np.int64).ravel()
    volume = int(arr.size)
    if volume == 0:
        return np.empty(0, dtype=np.int64) if as_numpy else []
    if int(arr.min()) < 0 or int(arr.max()) >= palette_size:
        raise ValueError(f"Block index out of range [0, {palette_size - 1}].")

    bits = litematic_bits_per_entry(palette_size)
    num_longs = (volume * bits + 63) // 64
    g = math.gcd(64, bits)
    period_entries = 64 // g
    period_words = bits // g
    n_periods = (volume + period_entries - 1) // period_entries
    padded_entries = n_periods * period_entries

    if padded_entries > volume:
        vals = np.zeros(padded_entries, dtype=np.uint64)
        vals[:volume] = arr.astype(np.uint64, copy=False)
    else:
        vals = arr.astype(np.uint64, copy=False)

    vals_2d = vals.reshape(n_periods, period_entries)
    out = np.zeros((n_periods, period_words), dtype=np.uint64)
    for k in range(period_entries):
        bp = k * bits
        w0 = bp >> 6
        off = np.uint64(bp & 63)
        w1 = (bp + bits - 1) >> 6
        col = vals_2d[:, k]
        out[:, w0] |= col << off
        if w1 != w0:
            out[:, w1] |= col >> (np.uint64(64) - off)

    signed = out.ravel()[:num_longs].view(np.int64)
    return signed if as_numpy else signed.tolist()


def decode_litematic_block_states(
    long_array: Sequence[int],
    volume: int,
    palette_size: int,
) -> List[int]:
    """Unpack Litematica spanning 64-bit signed longs into linear YZX palette indices."""
    if volume <= 0:
        return []
    bits = litematic_bits_per_entry(palette_size)
    expected_longs = (volume * bits + 63) // 64
    if len(long_array) < expected_longs:
        raise ValueError(
            f"Truncated Litematica BlockStates array: got {len(long_array)} longs, expected at least {expected_longs}."
        )
    words = np.asarray(long_array[:expected_longs], dtype=np.int64).view(np.uint64)
    idx = np.arange(volume, dtype=np.int64)
    bit_pos = idx * bits
    start_long = bit_pos >> 6
    end_long = (bit_pos + bits - 1) >> 6
    start_offset = (bit_pos & 63).astype(np.uint64)
    mask = np.uint64((1 << bits) - 1)

    lo = words[start_long] >> start_offset
    vals = lo & mask
    spanning = end_long != start_long
    if np.any(spanning):
        hi_shift = np.uint64(64) - start_offset[spanning]
        hi = words[end_long[spanning]] << hi_shift
        vals[spanning] = (lo[spanning] | hi) & mask
    return vals.astype(np.int64, copy=False).tolist()


def save_litematic(
    schem: SchematicData,
    out_path: Path,
    region_name: str = "Main",
    description: str = "Generated by OmniServer v3.0",
) -> Path:
    """Write a GZip-compressed Litematica v7 (.litematic) file using spanning 64-bit bit packing."""
    if schem.width <= 0 or schem.height <= 0 or schem.length <= 0:
        raise ValueError(f"Invalid schematic dimensions: {schem.width}x{schem.height}x{schem.length}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ordered_states = [state for state, _ in sorted(schem.palette.items(), key=lambda kv: kv[1])]
    palette_list = NbtList[Compound]()
    for state in ordered_states:
        base_name, props = _parse_blockstate_str(state)
        entry = Compound({"Name": String(base_name)})
        if props:
            entry["Properties"] = Compound({k: String(v) for k, v in sorted(props.items())})
        palette_list.append(entry)

    packed_longs = encode_litematic_block_states(schem.block_indices, len(ordered_states), as_numpy=True)

    reverse_palette = {idx: state for state, idx in schem.palette.items()}
    non_air_blocks = sum(
        1 for pid in schem.block_indices if reverse_palette.get(pid, "minecraft:air").split("[", 1)[0] not in AIR_BLOCKS
    )
    total_volume = schem.width * schem.height * schem.length

    tile_entities = NbtList[Compound]()
    for be in schem.block_entities:
        pos = be.get("Pos", [0, 0, 0])
        te = Compound(
            {
                "x": Int(int(pos[0])),
                "y": Int(int(pos[1])),
                "z": Int(int(pos[2])),
                "id": String(str(be.get("Id", ""))),
            }
        )
        for k, v in (be.get("Data") or {}).items():
            if str(k) in ("x", "y", "z", "id"):
                continue
            if v is not None:
                te[str(k)] = _python_to_nbt_value(v)
        tile_entities.append(te)

    now_ms = int(schem.metadata.get("Date", int(time.time() * 1000)))
    region_compound = Compound(
        {
            "Position": Compound(
                {
                    "x": Int(int(schem.offset[0])),
                    "y": Int(int(schem.offset[1])),
                    "z": Int(int(schem.offset[2])),
                }
            ),
            "Size": Compound(
                {
                    "x": Int(int(schem.width)),
                    "y": Int(int(schem.height)),
                    "z": Int(int(schem.length)),
                }
            ),
            "BlockStatePalette": palette_list,
            "BlockStates": LongArray(packed_longs),
            "TileEntities": tile_entities,
            "Entities": NbtList[Compound](),
            "PendingBlockTicks": NbtList[Compound](),
            "PendingFluidTicks": NbtList[Compound](),
        }
    )

    meta_compound = Compound(
        {
            "Name": String(str(schem.metadata.get("Name", "OmniSMP Litematic"))),
            "Author": String(str(schem.metadata.get("Author", "OmniSMP"))),
            "Description": String(description),
            "RegionCount": Int(1),
            "TimeCreated": Long(now_ms),
            "TimeModified": Long(now_ms),
            "TotalBlocks": Int(non_air_blocks),
            "TotalVolume": Int(total_volume),
            "EnclosingSize": Compound(
                {
                    "x": Int(int(schem.width)),
                    "y": Int(int(schem.height)),
                    "z": Int(int(schem.length)),
                }
            ),
        }
    )

    root = nbtlib.File(
        {
            "Version": Int(7),
            "SubVersion": Int(1),
            "MinecraftDataVersion": Int(int(schem.data_version)),
            "Metadata": meta_compound,
            "Regions": Compound({region_name: region_compound}),
        }
    )
    with gzip.open(out_path, "wb") as gz:
        root.write(gz)
    return out_path


def _parse_litematic_internal(path: Path) -> Tuple[Dict[str, Any], Dict[str, SchematicData]]:
    root, is_gzipped = _load_nbt_file(path, "litematic")

    errors: List[str] = []
    version = _safe_nbt_int(root, "Version", errors, default=0, required=True)
    sub_version = _safe_nbt_int(root, "SubVersion", errors, default=0, required=False)
    data_version = _safe_nbt_int(root, "MinecraftDataVersion", errors, default=0, required=True)
    if version < 4 or version > 7:
        errors.append(f"Unsupported Litematica version: {version}")
    if data_version <= 0:
        errors.append(f"Invalid or missing MinecraftDataVersion: {data_version}")

    meta_raw = root.get("Metadata")
    metadata: Dict[str, Any] = {}
    if isinstance(meta_raw, Compound):
        for k, v in meta_raw.items():
            if isinstance(v, Compound):
                metadata[str(k)] = {
                    str(ck): int(cv) for ck, cv in v.items() if isinstance(cv, (Byte, Short, Int, Long))
                }
            elif isinstance(v, (Byte, Short, Int, Long)):
                metadata[str(k)] = int(v)
            else:
                metadata[str(k)] = str(v)
    else:
        errors.append("Missing Metadata compound.")

    regions_tag = root.get("Regions")
    if not isinstance(regions_tag, Compound) or len(regions_tag) == 0:
        errors.append("Missing or empty Regions compound.")
        regions_tag = Compound()

    region_reports: Dict[str, Any] = {}
    parsed_regions: Dict[str, SchematicData] = {}
    total_non_air = 0
    total_volume = 0
    combined_freq: Counter[str] = Counter()

    for rname, rcomp in regions_tag.items():
        if not isinstance(rcomp, Compound):
            errors.append(f"Region '{rname}' is not an NBT Compound.")
            continue
        pos_tag = rcomp.get("Position")
        size_tag = rcomp.get("Size")
        if not isinstance(pos_tag, Compound):
            errors.append(f"Region '{rname}' missing Position compound.")
            pos_tag = Compound()
        if not isinstance(size_tag, Compound):
            errors.append(f"Region '{rname}' missing Size compound.")
            continue

        sx = _safe_nbt_int(size_tag, "x", errors, default=0, required=True)
        sy = _safe_nbt_int(size_tag, "y", errors, default=0, required=True)
        sz = _safe_nbt_int(size_tag, "z", errors, default=0, required=True)
        width, height, length = abs(sx), abs(sy), abs(sz)
        volume = width * height * length
        if volume <= 0:
            errors.append(f"Region '{rname}' has non-positive volume ({sx}x{sy}x{sz}).")
            continue
        if volume > MAX_VOXEL_CELLS:
            errors.append(f"Region '{rname}' volume {volume:,} exceeds safety limit ({MAX_VOXEL_CELLS:,}).")
            continue

        palette_tag = rcomp.get("BlockStatePalette")
        if not isinstance(palette_tag, (list, tuple, NbtList)) or len(palette_tag) == 0:
            errors.append(f"Region '{rname}' has missing or empty BlockStatePalette.")
            continue

        palette_states: List[str] = []
        palette_valid = True
        for entry_idx, entry in enumerate(palette_tag):
            if not isinstance(entry, Compound):
                errors.append(
                    f"Region '{rname}' BlockStatePalette[{entry_idx}] expected Compound, got {type(entry).__name__}."
                )
                palette_valid = False
                continue
            palette_states.append(_format_litematic_palette_entry(entry))

        if not palette_states or not palette_valid:
            continue

        bits = litematic_bits_per_entry(len(palette_states))
        expected_longs = (volume * bits + 63) // 64
        block_states_tag = rcomp.get("BlockStates")
        if block_states_tag is None or not isinstance(block_states_tag, (LongArray, list, tuple)):
            errors.append(f"Region '{rname}' missing or malformed BlockStates LongArray.")
            continue

        actual_longs = len(block_states_tag)
        if actual_longs != expected_longs:
            errors.append(
                f"Region '{rname}' BlockStates length {actual_longs} != expected {expected_longs} "
                f"(volume={volume}, bits={bits})."
            )

        decoded: List[int] = []
        try:
            decoded = decode_litematic_block_states(block_states_tag, volume, len(palette_states))
        except (ValueError, TypeError) as exc:
            errors.append(f"Region '{rname}': {exc}")

        region_freq: Counter[str] = Counter()
        unknown_ids = 0
        region_non_air = 0
        region_air = 0
        for pid in decoded:
            if pid < 0 or pid >= len(palette_states):
                unknown_ids += 1
                continue
            state = palette_states[pid]
            if state.split("[", 1)[0] in AIR_BLOCKS:
                region_air += 1
            else:
                region_non_air += 1
                region_freq[state] += 1
                combined_freq[state] += 1

        if unknown_ids > 0:
            errors.append(f"Region '{rname}' decoded {unknown_ids} out-of-range palette indices.")

        # Verify lossless re-encoding round-trip matches stored LongArray.
        if decoded and unknown_ids == 0 and actual_longs == expected_longs:
            reencoded_np = encode_litematic_block_states(decoded, len(palette_states), as_numpy=True)
            stored_np = np.asarray(block_states_tag, dtype=np.int64)
            if not np.array_equal(reencoded_np, stored_np):
                errors.append(f"Region '{rname}' spanning 64-bit round-trip mismatch.")

        tile_entities_tag = rcomp.get("TileEntities", [])
        entities_tag = rcomp.get("Entities", [])
        if not isinstance(tile_entities_tag, (list, tuple, NbtList)):
            errors.append(f"Region '{rname}' malformed TileEntities tag.")
            tile_entities_tag = []
        if not isinstance(entities_tag, (list, tuple, NbtList)):
            errors.append(f"Region '{rname}' malformed Entities tag.")
            entities_tag = []

        pos_xyz = [
            _safe_nbt_int(pos_tag, "x", errors, default=0),
            _safe_nbt_int(pos_tag, "y", errors, default=0),
            _safe_nbt_int(pos_tag, "z", errors, default=0),
        ]

        total_non_air += region_non_air
        total_volume += volume
        region_reports[str(rname)] = {
            "position": pos_xyz,
            "size": [sx, sy, sz],
            "abs_dimensions": [width, height, length],
            "volume": volume,
            "palette_size": len(palette_states),
            "bits_per_entry": bits,
            "long_array_length": actual_longs,
            "expected_long_array_length": expected_longs,
            "non_air_blocks": region_non_air,
            "air_blocks": region_air,
            "tile_entity_count": len(tile_entities_tag),
            "entity_count": len(entities_tag),
            "top_blocks": dict(region_freq.most_common(12)),
        }

        if decoded and unknown_ids == 0:
            pal_map: Dict[str, int] = {}
            remap: List[int] = []
            for st in palette_states:
                if st not in pal_map:
                    pal_map[st] = len(pal_map)
                remap.append(pal_map[st])
            remapped_indices = [remap[pid] for pid in decoded]
            parsed_bes: List[Dict[str, Any]] = []
            for te in tile_entities_tag:
                if isinstance(te, Compound) and "id" in te:
                    te_data = {
                        str(k): _nbt_to_python(v)
                        for k, v in te.items()
                        if str(k) not in ("x", "y", "z", "id")
                    }
                    parsed_bes.append(
                        {
                            "Pos": [int(te.get("x", 0)), int(te.get("y", 0)), int(te.get("z", 0))],
                            "Id": str(te["id"]),
                            "Data": te_data,
                        }
                    )
            parsed_regions[str(rname)] = SchematicData(
                version=3,
                data_version=data_version if data_version > 0 else 4189,
                width=width,
                height=height,
                length=length,
                offset=pos_xyz,
                metadata={
                    "Name": str(metadata.get("Name", rname)),
                    "Author": str(metadata.get("Author", "OmniSMP")),
                    "Date": int(metadata.get("TimeModified", int(time.time() * 1000))),
                },
                palette=pal_map,
                block_indices=remapped_indices,
                block_entities=parsed_bes,
            )

    meta_total_blocks = metadata.get("TotalBlocks")
    if isinstance(meta_total_blocks, int) and meta_total_blocks != total_non_air:
        errors.append(
            f"Metadata.TotalBlocks ({meta_total_blocks}) differs from decoded non-air blocks ({total_non_air})."
        )
    meta_total_vol = metadata.get("TotalVolume")
    if isinstance(meta_total_vol, int) and meta_total_vol != total_volume:
        errors.append(
            f"Metadata.TotalVolume ({meta_total_vol}) differs from region total volume ({total_volume})."
        )

    report = {
        "file": str(path),
        "file_size_bytes": path.stat().st_size,
        "gzip_compressed": is_gzipped,
        "version": version,
        "sub_version": sub_version,
        "minecraft_data_version": data_version,
        "metadata": metadata,
        "region_count": len(region_reports),
        "total_volume": total_volume,
        "total_non_air_blocks": total_non_air,
        "regions": region_reports,
        "top_blocks": dict(combined_freq.most_common(15)),
        "errors": errors,
        "valid": len(errors) == 0,
    }
    return report, parsed_regions


def inspect_litematic(path: Path) -> Dict[str, Any]:
    """Parse and round-trip verify a Litematica (.litematic) file."""
    report, _ = _parse_litematic_internal(path)
    return report


def load_litematic(path: Path, region_name: Optional[str] = None) -> SchematicData:
    """Load a validated region from a Litematica (.litematic) file into SchematicData."""
    report, regions = _parse_litematic_internal(path)
    if not report["valid"] or not regions:
        raise ValueError(f"Cannot load invalid litematic '{path.name}': {'; '.join(report['errors'])}")
    if region_name is not None:
        if region_name not in regions:
            raise ValueError(f"Region '{region_name}' not found in '{path.name}'. Available: {sorted(regions.keys())}")
        return regions[region_name]
    first_key = next(iter(regions.keys()))
    return regions[first_key]


def convert_schematic(
    src_path: Path,
    dst_path: Path,
    region_name: str = "Main",
) -> Dict[str, Any]:
    """Convert losslessly between Sponge Schematic (.schem) and Litematica (.litematic)."""
    src_ext = src_path.suffix.lower()
    dst_ext = dst_path.suffix.lower()
    if src_ext == ".schem":
        schem = load_schem(src_path)
    elif src_ext == ".litematic":
        schem = load_litematic(src_path)
    else:
        raise ValueError(f"Unsupported source schematic extension '{src_ext}'; expected .schem or .litematic.")

    if dst_ext == ".schem":
        out = save_schem_v3(schem, dst_path)
        verify = inspect_schem(out)
    elif dst_ext == ".litematic":
        out = save_litematic(schem, dst_path, region_name=region_name)
        verify = inspect_litematic(out)
    else:
        raise ValueError(f"Unsupported destination schematic extension '{dst_ext}'; expected .schem or .litematic.")

    return {
        "source": str(src_path),
        "destination": str(out),
        "source_format": src_ext.lstrip("."),
        "destination_format": dst_ext.lstrip("."),
        "dimensions": [schem.width, schem.height, schem.length],
        "palette_size": len(schem.palette),
        "valid": verify["valid"],
        "errors": verify["errors"],
    }


def export_mca_to_schematic(
    region_path: str | Path,
    out_path: Path,
    center: Tuple[int, int] = (0, 0),
    radius: int = 16,
    y_min: int = 0,
    y_max: int = 128,
    name: str = "OmniSMP Export",
    author: str = "OmniSMP",
    data_version: int = 4189,
    region_name: str = "Main",
) -> Dict[str, Any]:
    """Extract a bounding volume from Anvil .mca files and export as .schem or .litematic."""
    ext = out_path.suffix.lower()
    if ext not in (".schem", ".litematic"):
        raise ValueError(f"Unsupported export extension '{ext}'; expected .schem or .litematic.")
    volume = extract_voxel_volume(
        region_path=region_path,
        center=center,
        radius=radius,
        y_min=y_min,
        y_max=y_max,
        include_properties=True,
    )
    voxels_xyz: np.ndarray = volume["voxels"]
    size_x, size_y, size_z = voxels_xyz.shape
    # Transpose (X, Y, Z) -> (Y, Z, X) linear order used by both Sponge v3 and Litematica.
    yzx_flat = np.transpose(voxels_xyz, (1, 2, 0)).reshape(-1)
    palette_dict = {state: idx for idx, state in enumerate(volume["palette"])}
    dvs = volume["stats"].get("data_versions") or {}
    inferred_dv = max((int(k) for k in dvs.keys()), default=data_version) if dvs else data_version

    schem = SchematicData(
        version=3,
        data_version=inferred_dv,
        width=size_x,
        height=size_y,
        length=size_z,
        offset=list(volume["origin"]),
        metadata={"Name": name, "Author": author, "Date": int(time.time() * 1000)},
        palette=palette_dict,
        block_indices=yzx_flat.tolist(),
        block_entities=[],
    )
    if ext == ".schem":
        saved = save_schem_v3(schem, out_path)
        verify = inspect_schem(saved)
    else:
        saved = save_litematic(schem, out_path, region_name=region_name)
        verify = inspect_litematic(saved)

    return {
        "source": str(region_path),
        "destination": str(saved),
        "format": ext.lstrip("."),
        "dimensions": [size_x, size_y, size_z],
        "origin": list(volume["origin"]),
        "non_air_blocks": volume["stats"]["total_non_air_blocks"],
        "palette_size": len(palette_dict),
        "data_version": inferred_dv,
        "valid": verify["valid"],
        "errors": verify["errors"],
    }


# ---------------------------------------------------------------------------
# Operational Config Provisioner (LuckPerms, WorldGuard, FancyHolograms)
# ---------------------------------------------------------------------------


def _resolve_terrain_anchor(
    world_inspect: Optional[Path] = None,
    spawn_y: Optional[float] = None,
) -> Dict[str, Any]:
    """Determine spawn surface elevation from explicit --spawn-y or inspect-mca JSON."""
    if spawn_y is not None:
        sy = float(spawn_y)
        if not math.isfinite(sy) or sy < -64.0 or sy > 320.0:
            raise ValueError(f"spawn_y must be between -64 and 320, got {spawn_y}.")
        return {
            "source": "explicit_spawn_y",
            "y_surface": round(sy, 2),
            "world_min_y": -64.0,
            "world_max_y": 319.0,
        }

    if world_inspect is not None:
        inspect_path = Path(world_inspect)
        if not inspect_path.is_file():
            raise FileNotFoundError(f"World inspect JSON file does not exist: {inspect_path}")
        try:
            payload = json.loads(inspect_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise ValueError(f"Failed to parse world-inspect JSON '{inspect_path}': {exc}") from exc
        if not isinstance(payload, dict):
            raise ValueError(f"world-inspect JSON '{inspect_path}' must contain a JSON object.")

        bbox = payload.get("bounding_box")
        world_min_y = -64.0
        world_max_y = 319.0
        if isinstance(bbox, dict):
            bmin = bbox.get("min")
            bmax = bbox.get("max")
            if isinstance(bmin, list) and len(bmin) >= 2 and isinstance(bmin[1], (int, float)):
                world_min_y = float(bmin[1])
            if isinstance(bmax, list) and len(bmax) >= 2 and isinstance(bmax[1], (int, float)):
                world_max_y = float(bmax[1])

        y_surface: Optional[float] = None
        heightmap = payload.get("heightmap")
        if isinstance(heightmap, dict) and heightmap:
            center_ys: List[float] = []
            for coord_key, entry in heightmap.items():
                if not isinstance(entry, dict) or not isinstance(entry.get("y"), (int, float)):
                    continue
                parts = str(coord_key).split(",")
                if len(parts) != 2:
                    continue
                try:
                    cx = int(parts[0])
                    cz = int(parts[1])
                except ValueError:
                    continue
                if abs(cx) <= 12 and abs(cz) <= 12:
                    center_ys.append(float(entry["y"]))
            if center_ys:
                y_surface = float(statistics.median(center_ys))

        if y_surface is None:
            hm_summary = payload.get("heightmap_summary")
            if isinstance(hm_summary, dict) and isinstance(hm_summary.get("mean_y"), (int, float)):
                y_surface = float(hm_summary["mean_y"])

        if y_surface is None and isinstance(bbox, dict) and isinstance(bbox.get("max"), list) and len(bbox["max"]) >= 2:
            y_surface = float(bbox["max"][1])

        if y_surface is None:
            raise ValueError(
                f"world-inspect JSON '{inspect_path}' lacks heightmap, heightmap_summary.mean_y, or bounding_box."
            )

        return {
            "source": str(inspect_path),
            "y_surface": round(y_surface, 2),
            "world_min_y": world_min_y,
            "world_max_y": world_max_y,
        }

    return {
        "source": "default",
        "y_surface": 64.0,
        "world_min_y": -64.0,
        "world_max_y": 319.0,
    }


def provision_ops(
    preset: str,
    out_dir: Path,
    world_name: str = "world",
    world_inspect: Optional[Path] = None,
    spawn_y: Optional[float] = None,
) -> Dict[str, Any]:
    """Generate clean-room LuckPerms, WorldGuard, and FancyHolograms YAML files."""
    preset_norm = preset.strip().lower()
    if preset_norm not in ("horizon", "obsidian", "custom"):
        raise ValueError(f"Unknown ops preset '{preset}'. Expected horizon, obsidian, or custom.")

    anchor = _resolve_terrain_anchor(world_inspect=world_inspect, spawn_y=spawn_y)
    y_surface = float(anchor["y_surface"])
    world_min_y = float(anchor["world_min_y"])

    afk_min_y = max(-64.0, round(y_surface - 4.0, 1))
    afk_max_y = min(319.0, round(y_surface + 14.0, 1))
    if afk_max_y <= afk_min_y:
        afk_min_y = max(-64.0, round(afk_max_y - 10.0, 1))

    mine_floor_bound = world_min_y if world_inspect is not None else -64.0
    mine_min_y = max(mine_floor_bound, round(y_surface - 24.0, 1))
    mine_max_y = min(319.0, round(y_surface + 8.0, 1))
    if mine_max_y <= mine_min_y:
        mine_min_y = max(-64.0, round(mine_max_y - 16.0, 1))

    holo_welcome_y = max(-63.0, min(318.0, round(y_surface + 4.0, 1)))
    holo_board_y = max(-63.0, min(318.0, round(y_surface + 3.5, 1)))
    hologram_interval_ticks = 300

    out_dir.mkdir(parents=True, exist_ok=True)
    written: List[str] = []

    def _dump_yaml(rel_path: str, data: Dict[str, Any]) -> None:
        dest = out_dir / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        rendered = yaml.safe_dump(data, sort_keys=False, allow_unicode=False, width=120)
        # Round-trip parse verification before accepting output.
        parsed = yaml.safe_load(rendered)
        if not isinstance(parsed, dict):
            raise ValueError(f"Generated YAML failed round-trip check: {rel_path}")
        dest.write_text(rendered, encoding="utf-8")
        written.append(str(dest))

    # 1. LuckPerms declarative YAML storage config, groups, and tracks
    _dump_yaml(
        "plugins/LuckPerms/config.yml",
        {
            "server": f"omnisamp-{preset_norm}",
            "storage-method": "yaml",
            "sync-minutes": -1,
            "watch-files": True,
            "use-server-uuid-cache": False,
        },
    )

    if preset_norm == "horizon":
        default_perms = [
            "weight.10",
            "prefix.10.&8[&#8E929BMember&8] ",
            "omniplatform.use",
            "omniplatform.spawn",
            "omniplatform.home",
            "omniplatform.sethome",
            "omniplatform.homes.2",
            "omniplatform.warp",
            "omniplatform.tpa",
            "omniplatform.kits",
            "omniplatform.kit.starter",
            "omniplatform.lang",
            "omniplatform.balance",
            "omniplatform.pay",
            "omniplatform.baltop",
            "omnishop.use",
            "omnishop.sell",
            "omnishop.sellall",
            "omnishop.worth",
            "omniorders.use",
            "omniorders.create",
            "omniorders.fulfill",
            "omniauctions.use",
            "omniauctions.sell",
            "omniauctions.buy",
            "omniauctions.bid",
            "omnigens.use",
            "omnigens.place",
            "omnigens.upgrade",
            "omniafk.use",
            "omniafk.shop",
            "omniafk.warp",
            "omnibounty.use",
            "omnibounty.place",
            "omnibounty.top",
            "omnirtp.use",
            "omnirtp.channel.overworld",
            "omnirtp.channel.nether",
            "omnirtp.queue",
        ]
        vip_perms = [
            "weight.20",
            "prefix.20.&8[&#11D006VIP&8] ",
            "group.default",
            "omniplatform.homes.5",
            "omniplatform.kit.vip",
            "omnigens.rank.vip",
            "omniauctions.limit.8",
            "omniafk.multiplier.1.5",
        ]
        mvp_perms = [
            "weight.30",
            "prefix.30.&8[&#38BDF8MVP&8] ",
            "group.vip",
            "omniplatform.homes.10",
            "omniplatform.kit.mvp",
            "omniplatform.enderchest",
            "omnigens.rank.mvp",
            "omniauctions.limit.16",
            "omniafk.multiplier.2.0",
            "omnirtp.channel.end",
        ]
        admin_perms = [
            "weight.100",
            "prefix.100.&8[&#EF4444Admin&8] ",
            "group.mvp",
            "omniplatform.admin",
            "omnishop.admin",
            "omniorders.admin",
            "omniauctions.admin",
            "omnigens.admin",
            "omniafk.admin",
            "omnibounty.admin",
            "omnirtp.admin",
            "worldguard.*",
            "luckperms.*",
            "fancyholograms.admin",
        ]
    elif preset_norm == "obsidian":
        default_perms = [
            "weight.10",
            "prefix.10.&8[&#8E929BGladiator&8] ",
            "omniplatform.use",
            "omniplatform.spawn",
            "omniplatform.warp",
            "omniplatform.kits",
            "omniplatform.kit.starter",
            "omniplatform.lang",
            "omniplatform.balance",
            "omniplatform.baltop",
            "omnicombat.use",
            "omnicrates.use",
            "omnikoth.use",
            "omnimines.use",
            "omniupgrader.use",
            "omnishop.use",
            "omnishop.sell",
            "omniauctions.use",
            "omniafk.use",
            "omniafk.shop",
            "omnibounty.use",
            "omnibounty.place",
        ]
        vip_perms = [
            "weight.20",
            "prefix.20.&8[&#A855F7VIP&8] ",
            "group.default",
            "omniplatform.kit.vip",
            "omniplatform.enderchest",
            "omnimines.multiplier.1.25",
            "omniafk.multiplier.1.5",
        ]
        mvp_perms = [
            "weight.30",
            "prefix.30.&8[&#F59E0BMVP&8] ",
            "group.vip",
            "omniplatform.kit.mvp",
            "omnimines.multiplier.1.5",
            "omniupgrader.discount.10",
            "omniafk.multiplier.2.0",
        ]
        admin_perms = [
            "weight.100",
            "prefix.100.&8[&#EF4444Admin&8] ",
            "group.mvp",
            "omniplatform.admin",
            "omnicombat.admin",
            "omnicrates.admin",
            "omnikoth.admin",
            "omnimines.admin",
            "omniupgrader.admin",
            "omnishop.admin",
            "omniauctions.admin",
            "omniafk.admin",
            "omnibounty.admin",
            "worldguard.*",
            "luckperms.*",
            "fancyholograms.admin",
        ]
    else:
        default_perms = [
            "weight.10",
            "prefix.10.&8[&#94A3B8Player&8] ",
            "omniplatform.use",
            "omniplatform.spawn",
            "omniplatform.home",
            "omniplatform.sethome",
            "omniplatform.homes.2",
            "omnishop.use",
            "omniafk.use",
            "omnirtp.use",
        ]
        vip_perms = [
            "weight.20",
            "prefix.20.&8[&#22C55EVIP&8] ",
            "group.default",
            "omniplatform.homes.5",
            "omniafk.multiplier.1.5",
        ]
        mvp_perms = [
            "weight.30",
            "prefix.30.&8[&#3B82F6MVP&8] ",
            "group.vip",
            "omniplatform.homes.10",
            "omniafk.multiplier.2.0",
        ]
        admin_perms = [
            "weight.100",
            "prefix.100.&8[&#EF4444Admin&8] ",
            "group.mvp",
            "omniplatform.admin",
            "omnishop.admin",
            "omniafk.admin",
            "omnirtp.admin",
            "worldguard.*",
            "luckperms.*",
            "fancyholograms.admin",
        ]

    groups_map = {
        "default": default_perms,
        "vip": vip_perms,
        "mvp": mvp_perms,
        "admin": admin_perms,
    }
    for gname, gperms in groups_map.items():
        _dump_yaml(
            f"plugins/LuckPerms/yaml-storage/groups/{gname}.yml",
            {"name": gname, "permissions": gperms},
        )

    _dump_yaml(
        "plugins/LuckPerms/yaml-storage/tracks/donor.yml",
        {"name": "donor", "groups": ["default", "vip", "mvp"]},
    )
    _dump_yaml(
        "plugins/LuckPerms/yaml-storage/tracks/staff.yml",
        {"name": "staff", "groups": ["default", "admin"]},
    )

    # 2. WorldGuard regions.yml (spawn safezone, warzone PvP, afk_pool; never use build:deny anti-pattern)
    wg_regions: Dict[str, Any] = {
        "__global__": {
            "members": {},
            "flags": {
                "tnt": "deny",
                "creeper-explosion": "deny",
                "fire-spread": "deny",
                "lava-fire": "deny",
                "other-explosion": "deny",
            },
            "owners": {},
            "type": "global",
            "priority": 0,
        },
        "spawn": {
            "min": {"x": -48.0, "y": -64.0, "z": -48.0},
            "max": {"x": 48.0, "y": 319.0, "z": 48.0},
            "members": {},
            "flags": {
                "pvp": "deny",
                "invincible": "allow",
                "mob-spawning": "deny",
                "block-break": "deny",
                "block-place": "deny",
                "interact": "allow",
                "use": "allow",
                "fall-damage": "deny",
                "hunger": "deny",
                "block-trampling": "deny",
                "item-drop": "deny",
            },
            "owners": {},
            "type": "cuboid",
            "priority": 100,
        },
        "warzone": {
            "min": {"x": -128.0, "y": -64.0, "z": 52.0},
            "max": {"x": 128.0, "y": 319.0, "z": 220.0},
            "members": {},
            "flags": {
                "pvp": "allow",
                "invincible": "deny",
                "block-break": "deny",
                "block-place": "deny",
                "mob-spawning": "deny",
                "enderpearl": "allow",
                "chorus-fruit-teleport": "deny",
                "item-drop": "allow",
                "item-pickup": "allow",
            },
            "owners": {},
            "type": "cuboid",
            "priority": 50,
        },
        "afk_pool": {
            "min": {"x": 14.0, "y": afk_min_y, "z": -28.0},
            "max": {"x": 30.0, "y": afk_max_y, "z": -12.0},
            "members": {},
            "flags": {
                "pvp": "deny",
                "invincible": "allow",
                "mob-spawning": "deny",
                "block-break": "deny",
                "block-place": "deny",
                "damage-animals": "deny",
                "item-pickup": "deny",
                "fall-damage": "deny",
                "hunger": "deny",
            },
            "owners": {},
            "type": "cuboid",
            "priority": 120,
        },
    }
    if preset_norm == "obsidian":
        wg_regions["mine_chamber"] = {
            "min": {"x": -32.0, "y": mine_min_y, "z": 70.0},
            "max": {"x": 32.0, "y": mine_max_y, "z": 134.0},
            "members": {},
            "flags": {
                "pvp": "allow",
                "block-break": "allow",
                "block-place": "deny",
                "mob-spawning": "deny",
                "item-drop": "allow",
            },
            "owners": {},
            "type": "cuboid",
            "priority": 70,
        }

    _dump_yaml(
        f"plugins/WorldGuard/worlds/{world_name}/regions.yml",
        {"regions": wg_regions},
    )

    # 3. FancyHolograms spawn leaderboards YAML
    if preset_norm == "horizon":
        title_label = "OMNISMP - HORIZON"
        secondary_holo_id = "spawn_top_sell"
        secondary_lines = [
            "<aqua><bold>TOP ECONOMY SELLERS</bold></aqua>",
            "<dark_gray>-------------------------</dark_gray>",
            "<gray>1. <white>%omnishop_selltop_name_1% <gray>- <green>$%omnishop_selltop_value_1%",
            "<gray>2. <white>%omnishop_selltop_name_2% <gray>- <green>$%omnishop_selltop_value_2%",
            "<gray>3. <white>%omnishop_selltop_name_3% <gray>- <green>$%omnishop_selltop_value_3%",
            "<gray>4. <white>%omnishop_selltop_name_4% <gray>- <green>$%omnishop_selltop_value_4%",
            "<gray>5. <white>%omnishop_selltop_name_5% <gray>- <green>$%omnishop_selltop_value_5%",
        ]
    elif preset_norm == "obsidian":
        title_label = "OMNISMP - OBSIDIAN"
        secondary_holo_id = "spawn_top_bounties"
        secondary_lines = [
            "<red><bold>TOP BOUNTY HUNTERS</bold></red>",
            "<dark_gray>-------------------------</dark_gray>",
            "<gray>1. <white>%omnibounty_top_name_1% <gray>- <gold>$%omnibounty_top_value_1%",
            "<gray>2. <white>%omnibounty_top_name_2% <gray>- <gold>$%omnibounty_top_value_2%",
            "<gray>3. <white>%omnibounty_top_name_3% <gray>- <gold>$%omnibounty_top_value_3%",
            "<gray>4. <white>%omnibounty_top_name_4% <gray>- <gold>$%omnibounty_top_value_4%",
            "<gray>5. <white>%omnibounty_top_name_5% <gray>- <gold>$%omnibounty_top_value_5%",
        ]
    else:
        title_label = "OMNISMP SERVER"
        secondary_holo_id = "spawn_top_afk"
        secondary_lines = [
            "<light_purple><bold>TOP AFK SHARDS</bold></light_purple>",
            "<dark_gray>-------------------------</dark_gray>",
            "<gray>1. <white>%omniafk_top_name_1% <gray>- <aqua>%omniafk_top_value_1%",
            "<gray>2. <white>%omniafk_top_name_2% <gray>- <aqua>%omniafk_top_value_2%",
            "<gray>3. <white>%omniafk_top_name_3% <gray>- <aqua>%omniafk_top_value_3%",
            "<gray>4. <white>%omniafk_top_name_4% <gray>- <aqua>%omniafk_top_value_4%",
            "<gray>5. <white>%omniafk_top_name_5% <gray>- <aqua>%omniafk_top_value_5%",
        ]

    def _holo_entry(
        x: float,
        y: float,
        z: float,
        lines: List[str],
        interval: int = hologram_interval_ticks,
    ) -> Dict[str, Any]:
        return {
            "type": "TEXT",
            "location": {
                "world": world_name,
                "x": x,
                "y": y,
                "z": z,
                "yaw": 0.0,
                "pitch": 0.0,
            },
            "visibility_distance": 32,
            "visibility": "ALL",
            "persistent": True,
            "scale_x": 1.0,
            "scale_y": 1.0,
            "scale_z": 1.0,
            "shadow_radius": 0.0,
            "shadow_strength": 1.0,
            "text": lines,
            "text_shadow": True,
            "see_through": False,
            "text_alignment": "center",
            "update_text_interval": interval,
            "billboard": "CENTER",
            "background": "#66000000",
        }

    holograms_doc = {
        "version": 2,
        "holograms": {
            "spawn_welcome": _holo_entry(
                0.5,
                holo_welcome_y,
                -8.5,
                [
                    f"<gold><bold>{title_label}</bold></gold>",
                    "<gray>Type <yellow>/menu</yellow> to open the server hub",
                    "<gray>Online Players: <green>%server_online%</green>",
                ],
                interval=hologram_interval_ticks,
            ),
            "spawn_top_balance": _holo_entry(
                -6.5,
                holo_board_y,
                -10.5,
                [
                    "<gold><bold>TOP BALANCE LEADERBOARD</bold></gold>",
                    "<dark_gray>-------------------------</dark_gray>",
                    "<gray>1. <white>%omniplatform_baltop_name_1% <gray>- <green>$%omniplatform_baltop_val_1%",
                    "<gray>2. <white>%omniplatform_baltop_name_2% <gray>- <green>$%omniplatform_baltop_val_2%",
                    "<gray>3. <white>%omniplatform_baltop_name_3% <gray>- <green>$%omniplatform_baltop_val_3%",
                    "<gray>4. <white>%omniplatform_baltop_name_4% <gray>- <green>$%omniplatform_baltop_val_4%",
                    "<gray>5. <white>%omniplatform_baltop_name_5% <gray>- <green>$%omniplatform_baltop_val_5%",
                ],
                interval=hologram_interval_ticks,
            ),
            secondary_holo_id: _holo_entry(
                6.5,
                holo_board_y,
                -10.5,
                secondary_lines,
                interval=hologram_interval_ticks,
            ),
        },
    }
    _dump_yaml("plugins/FancyHolograms/holograms.yml", holograms_doc)

    return {
        "preset": preset_norm,
        "world": world_name,
        "out_dir": str(out_dir),
        "terrain_anchor": anchor,
        "hologram_update_interval_ticks": hologram_interval_ticks,
        "hologram_update_interval_seconds": hologram_interval_ticks // 20,
        "luckperms_groups": sorted(groups_map.keys()),
        "luckperms_tracks": ["donor", "staff"],
        "worldguard_regions": sorted(wg_regions.keys()),
        "fancyholograms_ids": sorted(holograms_doc["holograms"].keys()),
        "files_written": written,
        "file_count": len(written),
        "valid": True,
    }


# ---------------------------------------------------------------------------
# Performance Bottleneck Analyzer (Paper/Folia Logs + Spark JSON / .sparkprofile)
# ---------------------------------------------------------------------------

LOG_TIMESTAMP_RE = re.compile(r"^\[(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,3}))?(?:\s+[A-Z]+)?\]")
LOG_PREFIX_STRIP_RE = re.compile(r"^(?:\[[^\]]+\]\s*)+:?\s*")
TPS_LINE_RE = re.compile(
    r"TPS\s+from\s+last\s+[^:]+:\s*([0-9.*,\s]+)",
    re.IGNORECASE,
)
FOLIA_REGION_TPS_RE = re.compile(
    r"(?:(?:Lowest|Median|Highest)\s+Region\s+TPS|Region\s+(?:#\d+|\[[^\]]+\])[^:]*?\bTPS)\s*:\s*([0-9.*,\s]+)",
    re.IGNORECASE,
)
FOLIA_REGION_INLINE_RE = re.compile(
    r"Region\s+(?:#\d+|\[[^\]]+\])[^:]*:\s*\*?(\d+(?:\.\d+)?)\s*TPS(?:[,(\s]+(\d+(?:\.\d+)?)\s*ms(?:\s*MSPT)?)?",
    re.IGNORECASE,
)
MSPT_HEADER_RE = re.compile(
    r"(?:Server\s+)?tick\s+times\s*\([^)]*\)\s*(?:from\s+last[^:]*)?:\s*$",
    re.IGNORECASE,
)
MSPT_LINE_RE = re.compile(
    r"(?:(?:Server\s+)?Tick\s+times\s*\([^)]+\)(?:\s*from\s+last[^:]+)?|MSPT(?:\s*\([^)]+\))?)\s*:\s*([0-9.,/\s]+)",
    re.IGNORECASE,
)
MSPT_VALUES_RE = re.compile(r"\d+(?:\.\d+)?\s*/\s*\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?")
CANT_KEEP_UP_RE = re.compile(
    r"Can't\s+keep\s+up!.*Running\s+(\d+)ms\s+or\s+(\d+)\s+ticks?\s+behind",
    re.IGNORECASE,
)
WATCHDOG_RE = re.compile(
    r"(?:The\s+server\s+has\s+not\s+responded\s+for\s+(\d+)\s+seconds|Paper\s+Watchdog\s+Thread)",
    re.IGNORECASE,
)
GC_PAUSE_RE = re.compile(
    r"(G1\s+Evacuation\s+Pause|Pause\s+Young|Pause\s+Full|ZGC\s+Allocation\s+Stall|Allocation\s+Stall|GC\s+pause)",
    re.IGNORECASE,
)
DURATION_MS_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(ms|secs?|s)\b", re.IGNORECASE)
PLUGIN_ENABLE_RE = re.compile(
    r"\[([A-Za-z0-9_.-]+)\]\s+Enabling\s+([A-Za-z0-9_.-]+)\s+v?([^\s]+)(?:.*?\((?:took\s+)?(\d+(?:\.\d+)?)\s*(ms|s)\))?",
    re.IGNORECASE,
)
PLUGIN_DONE_TIMING_RE = re.compile(
    r"\[([A-Za-z0-9_.-]+)\]\s+.*?(?:enabled|loaded|initialized).*?(?:in|took)\s+(\d+(?:\.\d+)?)\s*(ms|s)\b",
    re.IGNORECASE,
)
SERVER_DONE_RE = re.compile(r'Done\s+\((\d+(?:\.\d+)?)s\)!', re.IGNORECASE)


def _safe_float(val: Any) -> Optional[float]:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, float)):
        fval = float(val)
        return fval if math.isfinite(fval) else None
    if isinstance(val, str):
        cleaned = val.strip().rstrip("%").strip()
        if not cleaned:
            return None
        try:
            fval = float(cleaned)
            return fval if math.isfinite(fval) else None
        except ValueError:
            return None
    return None


def _safe_int(val: Any) -> Optional[int]:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, int):
        return val
    fval = _safe_float(val)
    if fval is None:
        return None
    return int(round(fval))


def _timestamp_to_ms(match: re.Match[str]) -> Tuple[int, bool]:
    hh = int(match.group(1))
    mm = int(match.group(2))
    ss = int(match.group(3))
    has_subsec = match.group(4) is not None
    ms_raw = match.group(4) or "0"
    ms = int(ms_raw.ljust(3, "0")[:3])
    return ((hh * 3600 + mm * 60 + ss) * 1000) + ms, has_subsec


def _parse_duration_ms(text: str) -> Optional[float]:
    m = DURATION_MS_RE.search(text)
    if not m:
        return None
    val = float(m.group(1))
    unit = m.group(2).lower()
    return val * 1000.0 if unit.startswith("s") else val


def _read_pb_varint(buf: bytes, pos: int) -> Tuple[int, int]:
    val = 0
    shift = 0
    total = len(buf)
    while pos < total:
        b = buf[pos]
        pos += 1
        val |= (b & 0x7F) << shift
        if (b & 0x80) == 0:
            return val, pos
        shift += 7
        if shift > 70:
            raise ValueError("Invalid protobuf varint.")
    raise ValueError("Truncated protobuf varint.")


def _parse_pb_fields(buf: bytes) -> List[Tuple[int, int, Any]]:
    fields: List[Tuple[int, int, Any]] = []
    pos = 0
    total = len(buf)
    while pos < total:
        tag, pos = _read_pb_varint(buf, pos)
        field_num = tag >> 3
        wire_type = tag & 0x07
        if wire_type == 0:
            val, pos = _read_pb_varint(buf, pos)
            fields.append((field_num, wire_type, val))
        elif wire_type == 1:
            if pos + 8 > total:
                raise ValueError("Truncated protobuf 64-bit value.")
            val = struct.unpack_from("<d", buf, pos)[0]
            pos += 8
            fields.append((field_num, wire_type, val))
        elif wire_type == 2:
            length, pos = _read_pb_varint(buf, pos)
            if pos + length > total:
                raise ValueError("Truncated protobuf length-delimited field.")
            fields.append((field_num, wire_type, buf[pos : pos + length]))
            pos += length
        elif wire_type == 5:
            if pos + 4 > total:
                raise ValueError("Truncated protobuf 32-bit value.")
            val = struct.unpack_from("<f", buf, pos)[0]
            pos += 4
            fields.append((field_num, wire_type, val))
        else:
            raise ValueError(f"Unsupported protobuf wire type {wire_type}.")
    return fields


_SAMPLER_MODE_NAMES: dict[int, str] = {0: "EXECUTION", 1: "ALLOCATION", 2: "LOCK"}
_SAMPLER_ENGINE_NAMES: dict[int, str] = {0: "JAVA", 1: "ASYNC"}
_TICK_THREAD_RE = re.compile(
    r"^(?:Server thread|Region Scheduler Thread(?: #\d+)?|Global Region Thread|Tick Thread)$",
    re.IGNORECASE,
)
_JVM_PKG_PREFIXES: tuple[str, ...] = ("java.", "javax.", "jdk.", "sun.", "com.sun.", "org.openjdk.")
_SERVER_CORE_PKG_PREFIXES: tuple[str, ...] = (
    "net.minecraft.",
    "com.mojang.",
    "org.bukkit.",
    "org.spigotmc.",
    "io.papermc.",
    "com.destroystokyo.paper.",
    "ca.spottedleaf.",
    "org.purpurmc.",
)
_LIBRARY_PKG_PREFIXES: tuple[str, ...] = (
    "org.sqlite.",
    "com.zaxxer.hikari.",
    "it.unimi.dsi.fastutil.",
    "io.netty.",
    "com.google.",
    "org.apache.",
    "org.mariadb.",
    "com.mysql.",
    "org.postgresql.",
)
_SPARK_DFS_MAX_VISITS = 500_000
_BLOCKING_IO_SIGNATURES: tuple[str, ...] = (
    "java.sql.",
    "org.sqlite.",
    "com.zaxxer.hikari.",
    "java.net.Socket",
    "sun.nio.ch.FileChannelImpl",
)


def _to_int32(varint_val: int) -> int:
    v = int(varint_val) & 0xFFFFFFFF
    return v - 0x100000000 if v >= 0x80000000 else v


def _decode_packed_doubles(raw: bytes) -> List[float]:
    if len(raw) % 8 != 0:
        raise ValueError(f"Invalid packed double length: {len(raw)}")
    count = len(raw) // 8
    return list(struct.unpack(f"<{count}d", raw)) if count else []


def _decode_packed_varints(raw: bytes) -> List[int]:
    out: List[int] = []
    pos = 0
    total = len(raw)
    while pos < total:
        val, pos = _read_pb_varint(raw, pos)
        out.append(_to_int32(val))
    return out


def _decode_pb_string_map_entry(raw: bytes) -> Tuple[str, str]:
    key = ""
    value = ""
    for fnum, wt, val in _parse_pb_fields(raw):
        if fnum == 1 and wt == 2:
            key = val.decode("utf-8", errors="replace")
        elif fnum == 2 and wt == 2:
            value = val.decode("utf-8", errors="replace")
    return key, value


def _decode_stack_trace_node_pb(raw: bytes, depth: int = 0) -> Dict[str, Any]:
    if depth > 512:
        raise ValueError("Exceeded maximum StackTraceNode nesting depth (512).")
    node: Dict[str, Any] = {
        "className": "",
        "methodName": "",
        "methodDesc": "",
        "lineNumber": -1,
        "parentLineNumber": -1,
        "times": [],
        "time": 0.0,
        "childrenRefs": [],
        "children": [],
    }
    for fnum, wt, val in _parse_pb_fields(raw):
        if fnum == 1 and wt == 1:
            node["time"] = float(val)
        elif fnum == 2 and wt == 2:
            node["children"].append(_decode_stack_trace_node_pb(val, depth + 1))
        elif fnum == 3 and wt == 2:
            node["className"] = val.decode("utf-8", errors="replace")
        elif fnum == 4 and wt == 2:
            node["methodName"] = val.decode("utf-8", errors="replace")
        elif fnum == 5 and wt == 0:
            node["parentLineNumber"] = _to_int32(val)
        elif fnum == 6 and wt == 0:
            node["lineNumber"] = _to_int32(val)
        elif fnum == 7 and wt == 2:
            node["methodDesc"] = val.decode("utf-8", errors="replace")
        elif fnum == 8:
            if wt == 2:
                node["times"].extend(_decode_packed_doubles(val))
            elif wt == 1:
                node["times"].append(float(val))
        elif fnum == 9:
            if wt == 2:
                node["childrenRefs"].extend(_decode_packed_varints(val))
            elif wt == 0:
                node["childrenRefs"].append(_to_int32(val))
    return node


def _decode_thread_node_pb(raw: bytes) -> Dict[str, Any]:
    thread: Dict[str, Any] = {
        "name": "",
        "time": 0.0,
        "times": [],
        "children": [],
        "childrenRefs": [],
    }
    for fnum, wt, val in _parse_pb_fields(raw):
        if fnum == 1 and wt == 2:
            thread["name"] = val.decode("utf-8", errors="replace")
        elif fnum == 2 and wt == 1:
            thread["time"] = float(val)
        elif fnum == 3 and wt == 2:
            thread["children"].append(_decode_stack_trace_node_pb(val, 0))
        elif fnum == 4:
            if wt == 2:
                thread["times"].extend(_decode_packed_doubles(val))
            elif wt == 1:
                thread["times"].append(float(val))
        elif fnum == 5:
            if wt == 2:
                thread["childrenRefs"].extend(_decode_packed_varints(val))
            elif wt == 0:
                thread["childrenRefs"].append(_to_int32(val))
    return thread


def _decode_sparkprofile_bytes(raw_bytes: bytes) -> Dict[str, Any]:
    """Decode Spark .sparkprofile (gzipped SamplerData protobuf) including threads call trees."""
    data = gzip.decompress(raw_bytes) if raw_bytes[:2] == b"\x1f\x8b" else raw_bytes
    top_fields = _parse_pb_fields(data)
    meta_bytes = next((v for fnum, wt, v in top_fields if fnum == 1 and wt == 2), None)

    meta_out: Dict[str, Any] = {}
    pstats: Dict[str, Any] = {}
    sstats: Dict[str, Any] = {}

    if meta_bytes is not None:
        meta_fields = _parse_pb_fields(meta_bytes)
        pstats_bytes = None
        sstats_bytes = None
        sources_meta: Dict[str, Dict[str, Any]] = {}
        for fnum, wt, val in meta_fields:
            if fnum == 2 and wt == 0:
                meta_out["startTime"] = int(val)
            elif fnum == 3 and wt == 0:
                meta_out["interval"] = _to_int32(val)
            elif fnum == 8 and wt == 2:
                pstats_bytes = val
            elif fnum == 9 and wt == 2:
                sstats_bytes = val
            elif fnum == 11 and wt == 0:
                meta_out["endTime"] = int(val)
            elif fnum == 12 and wt == 0:
                meta_out["numberOfTicks"] = _to_int32(val)
            elif fnum == 13 and wt == 2:
                s_key = ""
                s_info: Dict[str, Any] = {}
                for ef, ewt, eval_ in _parse_pb_fields(val):
                    if ef == 1 and ewt == 2:
                        s_key = eval_.decode("utf-8", errors="replace")
                    elif ef == 2 and ewt == 2:
                        for pf, pwt, pval in _parse_pb_fields(eval_):
                            if pf == 1 and pwt == 2:
                                s_info["name"] = pval.decode("utf-8", errors="replace")
                            elif pf == 2 and pwt == 2:
                                s_info["version"] = pval.decode("utf-8", errors="replace")
                            elif pf == 3 and pwt == 2:
                                s_info["author"] = pval.decode("utf-8", errors="replace")
                            elif pf == 4 and pwt == 2:
                                s_info["description"] = pval.decode("utf-8", errors="replace")
                            elif pf == 5 and pwt == 0:
                                s_info["builtIn"] = bool(pval)
                if s_key:
                    sources_meta[s_key] = s_info
            elif fnum == 15 and wt == 0:
                meta_out["samplerMode"] = _SAMPLER_MODE_NAMES.get(int(val), str(val))
            elif fnum == 16 and wt == 0:
                meta_out["samplerEngine"] = _SAMPLER_ENGINE_NAMES.get(int(val), str(val))
            elif fnum == 17 and wt == 2:
                meta_out["samplerEngineVersion"] = val.decode("utf-8", errors="replace")

        if sources_meta:
            meta_out["sources"] = sources_meta

        if pstats_bytes is not None:
            for fnum, wt, val in _parse_pb_fields(pstats_bytes):
                if fnum == 1 and wt == 2:
                    mem_out = pstats.setdefault("memory", {})
                    for mf, mwt, mval in _parse_pb_fields(val):
                        if mwt == 2 and mf in (1, 2):
                            sub: Dict[str, Any] = {}
                            for sf, swt, sval in _parse_pb_fields(mval):
                                if swt == 0:
                                    mkey = {1: "used", 2: "committed", 3: "init", 4: "max"}.get(sf)
                                    if mkey:
                                        sub[mkey] = int(sval)
                            if sub:
                                mem_out["heap" if mf == 1 else "nonHeap"] = sub
                elif fnum == 2 and wt == 2:
                    gc_map = pstats.setdefault("gc", {})
                    g_key = ""
                    g_val: Dict[str, Any] = {}
                    for ef, ewt, eval_ in _parse_pb_fields(val):
                        if ef == 1 and ewt == 2:
                            g_key = eval_.decode("utf-8", errors="replace")
                        elif ef == 2 and ewt == 2:
                            for gf, gwt, gfv in _parse_pb_fields(eval_):
                                if gf == 1 and gwt == 0:
                                    g_val["total"] = int(gfv)
                                elif gf == 2 and gwt == 1:
                                    g_val["avgTime"] = float(gfv)
                                elif gf == 3 and gwt == 1:
                                    g_val["avgFrequency"] = float(gfv)
                    if g_key and g_val:
                        gc_map[g_key] = g_val
                elif fnum == 3 and wt == 0:
                    pstats["uptime"] = int(val)
                elif fnum == 4 and wt == 2:
                    tps_out: Dict[str, float] = {}
                    for tf, twt, tval in _parse_pb_fields(val):
                        if twt == 1:
                            key = {1: "last1m", 2: "last5m", 3: "last15m"}.get(tf)
                            if key:
                                tps_out[key] = float(tval)
                    if tps_out:
                        pstats["tps"] = tps_out
                elif fnum == 5 and wt == 2:
                    mspt_out: Dict[str, Any] = {}
                    for mf, mwt, mval in _parse_pb_fields(val):
                        if mwt == 2 and mf in (1, 2):
                            win: Dict[str, float] = {}
                            for wf, wwt, wval in _parse_pb_fields(mval):
                                if wwt == 1:
                                    wkey = {1: "mean", 2: "max", 3: "min", 4: "median", 5: "percentile95"}.get(wf)
                                    if wkey:
                                        win[wkey] = float(wval)
                            if win:
                                mspt_out["last1m" if mf == 1 else "last5m"] = win
                    if mspt_out:
                        pstats["mspt"] = mspt_out
                elif fnum == 6 and wt == 2:
                    ping_out: Dict[str, Any] = {}
                    for pf, pwt, pval in _parse_pb_fields(val):
                        if pwt == 2 and pf == 1:
                            win = {}
                            for wf, wwt, wval in _parse_pb_fields(pval):
                                if wwt == 1:
                                    wkey = {1: "mean", 2: "max", 3: "min", 4: "median", 5: "percentile95"}.get(wf)
                                    if wkey:
                                        win[wkey] = float(wval)
                            if win:
                                ping_out["last15m"] = win
                    if ping_out:
                        pstats["ping"] = ping_out
                elif fnum == 7 and wt == 0:
                    pstats["playerCount"] = int(val)

        if sstats_bytes is not None:
            for fnum, wt, val in _parse_pb_fields(sstats_bytes):
                if fnum == 1 and wt == 2:
                    cpu_out: Dict[str, Any] = {}
                    for cf, cwt, cval in _parse_pb_fields(val):
                        if cwt == 0 and cf == 1:
                            cpu_out["threads"] = int(cval)
                        elif cwt == 2 and cf in (2, 3):
                            usage: Dict[str, float] = {}
                            for uf, uwt, uval in _parse_pb_fields(cval):
                                if uwt == 1:
                                    key = {1: "last1m", 2: "last15m", 3: "last15m_ext"}.get(uf)
                                    if key:
                                        usage[key] = float(uval)
                            if usage:
                                cpu_out["processUsage" if cf == 2 else "systemUsage"] = usage
                    if cpu_out:
                        sstats["cpu"] = cpu_out
                elif fnum == 2 and wt == 2:
                    sys_mem: Dict[str, Any] = {}
                    for mf, mwt, mval in _parse_pb_fields(val):
                        if mwt == 2 and mf in (1, 2):
                            pool: Dict[str, int] = {}
                            for sf, swt, sval in _parse_pb_fields(mval):
                                if swt == 0:
                                    pkey = {1: "used", 2: "total"}.get(sf)
                                    if pkey:
                                        pool[pkey] = int(sval)
                            if pool:
                                sys_mem["physical" if mf == 1 else "swap"] = pool
                    if sys_mem:
                        sstats["memory"] = sys_mem

        if pstats:
            meta_out["platformStatistics"] = pstats
        if sstats:
            meta_out["systemStatistics"] = sstats

    threads_out: List[Dict[str, Any]] = []
    class_sources: Dict[str, str] = {}
    method_sources: Dict[str, str] = {}
    line_sources: Dict[str, str] = {}
    time_windows: List[int] = []

    for fnum, wt, val in top_fields:
        if fnum == 2 and wt == 2:
            threads_out.append(_decode_thread_node_pb(val))
        elif fnum == 3 and wt == 2:
            k, v = _decode_pb_string_map_entry(val)
            if k:
                class_sources[k] = v
        elif fnum == 4 and wt == 2:
            k, v = _decode_pb_string_map_entry(val)
            if k:
                method_sources[k] = v
        elif fnum == 5 and wt == 2:
            k, v = _decode_pb_string_map_entry(val)
            if k:
                line_sources[k] = v
        elif fnum == 6:
            if wt == 2:
                time_windows.extend(_decode_packed_varints(val))
            elif wt == 0:
                time_windows.append(_to_int32(val))

    out: Dict[str, Any] = {}
    if meta_out:
        out["metadata"] = meta_out
    if threads_out:
        out["threads"] = threads_out
    if class_sources:
        out["classSources"] = class_sources
    if method_sources:
        out["methodSources"] = method_sources
    if line_sources:
        out["lineSources"] = line_sources
    if time_windows:
        out["timeWindows"] = time_windows
    return out


def _classify_frame_source(
    class_name: str,
    method_name: str,
    method_desc: str,
    line_number: Optional[int],
    class_sources: Dict[str, str],
    method_sources: Dict[str, str],
    line_sources: Dict[str, str],
) -> Tuple[str, str, str, bool]:
    """Resolve (source_name, layer, package_group, explicit_source) for a Spark stack frame."""
    clean_cls = class_name.strip()
    parts = [p for p in clean_cls.split(".") if p]
    package_group = f"{parts[0]}.{parts[1]}.*" if len(parts) >= 2 else (clean_cls or "unknown")

    if clean_cls.startswith(_JVM_PKG_PREFIXES):
        layer = "jvm"
    elif clean_cls.startswith(_SERVER_CORE_PKG_PREFIXES):
        layer = "server_core"
    elif clean_cls.startswith(_LIBRARY_PKG_PREFIXES):
        layer = "library"
    else:
        layer = "plugin"

    explicit: Optional[str] = None
    if line_number is not None and line_number > 0:
        explicit = line_sources.get(f"{clean_cls};{line_number}")
    if not explicit and method_desc:
        explicit = method_sources.get(f"{clean_cls};{method_name};{method_desc}")
    if not explicit:
        explicit = class_sources.get(clean_cls)
    if not explicit and "$" in clean_cls:
        explicit = class_sources.get(clean_cls.split("$", 1)[0])

    if explicit:
        return explicit, layer, package_group, True

    if layer == "plugin":
        fallback = ".".join(parts[:3]) if len(parts) >= 3 else (clean_cls or "unknown")
        return fallback, layer, package_group, False
    return package_group, layer, package_group, False


def _node_inclusive_time(node: Dict[str, Any]) -> float:
    times = node.get("times")
    if isinstance(times, list) and times:
        total = 0.0
        for t in times:
            ft = _safe_float(t)
            if ft is not None:
                total += ft
        return total
    legacy = _safe_float(node.get("time"))
    return legacy if legacy is not None else 0.0


def _analyze_spark_flamegraph(
    payload: Dict[str, Any],
    metadata_block: Dict[str, Any],
    max_visits: int = _SPARK_DFS_MAX_VISITS,
) -> Tuple[Optional[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], int]:
    """Decode Spark call-tree threads into hotspot rankings, plugin attribution, and SPARK-HOTSPOT warnings."""
    raw_threads = payload.get("threads")
    if not isinstance(raw_threads, list) or not raw_threads:
        return None, [], [], 0

    class_sources = payload.get("classSources") or payload.get("class_sources") or {}
    method_sources = payload.get("methodSources") or payload.get("method_sources") or {}
    line_sources = payload.get("lineSources") or payload.get("line_sources") or {}
    if not isinstance(class_sources, dict):
        class_sources = {}
    if not isinstance(method_sources, dict):
        method_sources = {}
    if not isinstance(line_sources, dict):
        line_sources = {}

    sampler_mode = str(metadata_block.get("samplerMode") or metadata_block.get("sampler_mode") or "EXECUTION").upper()
    sampler_engine = str(metadata_block.get("samplerEngine") or metadata_block.get("sampler_engine") or "JAVA").upper()
    interval_us = _safe_int(metadata_block.get("interval"))
    number_of_ticks = _safe_int(metadata_block.get("numberOfTicks", metadata_block.get("number_of_ticks"))) or 0
    time_windows = payload.get("timeWindows") or payload.get("time_windows") or []
    time_window_count = len(time_windows) if isinstance(time_windows, list) else 0

    # Determine thread totals and select primary tick threads.
    thread_entries: List[Tuple[Dict[str, Any], str, float, bool]] = []
    for idx, tnode in enumerate(raw_threads):
        if not isinstance(tnode, dict):
            continue
        tname = str(tnode.get("name") or f"Thread-{idx}")
        t_total = _node_inclusive_time(tnode)
        if t_total <= 0.0:
            children = tnode.get("children") or []
            refs = tnode.get("childrenRefs") or tnode.get("children_refs") or []
            if refs and isinstance(children, list):
                t_total = sum(
                    _node_inclusive_time(children[r])
                    for r in dict.fromkeys(refs)
                    if isinstance(r, int) and 0 <= r < len(children) and isinstance(children[r], dict)
                )
            elif isinstance(children, list):
                t_total = sum(_node_inclusive_time(c) for c in children if isinstance(c, dict))
        is_tick = bool(_TICK_THREAD_RE.match(tname))
        thread_entries.append((tnode, tname, t_total, is_tick))

    if not thread_entries:
        return None, [], [], 0

    if not any(is_tick for _, _, _, is_tick in thread_entries):
        max_idx = max(range(len(thread_entries)), key=lambda i: thread_entries[i][2])
        tnode, tname, t_total, _ = thread_entries[max_idx]
        thread_entries[max_idx] = (tnode, tname, t_total, True)

    primary_threads = [tname for _, tname, _, is_tick in thread_entries if is_tick]
    primary_total_ms = sum(t_total for _, _, t_total, is_tick in thread_entries if is_tick)

    thread_summaries: List[Dict[str, Any]] = []
    method_agg: Dict[Tuple[str, str, str, Optional[int]], Dict[str, Any]] = {}
    plugin_incl_ms: Dict[str, float] = {}
    plugin_self_ms: Dict[str, float] = {}
    total_nodes_decoded = 0
    truncated_by_visit_budget = False

    for tnode, tname, t_total, is_tick in thread_entries:
        pool = tnode.get("children") if isinstance(tnode.get("children"), list) else []
        root_refs = tnode.get("childrenRefs") or tnode.get("children_refs") or []
        use_flat_pool = bool(root_refs) or any(
            isinstance(c, dict) and bool(c.get("childrenRefs") or c.get("children_refs"))
            for c in pool
        )

        thread_node_count = 0
        active_methods: set[Tuple[str, str, str, Optional[int]]] = set()
        active_plugins: set[str] = set()

        def _visit_flat(node_idx: int, visited_path: set[int], depth: int) -> None:
            nonlocal thread_node_count, total_nodes_decoded, truncated_by_visit_budget
            if total_nodes_decoded >= max_visits:
                truncated_by_visit_budget = True
                return
            if depth > 512 or node_idx in visited_path or not (0 <= node_idx < len(pool)):
                return
            node = pool[node_idx]
            if not isinstance(node, dict):
                return
            thread_node_count += 1
            total_nodes_decoded += 1

            incl_ms = _node_inclusive_time(node)
            c_refs = list(dict.fromkeys(node.get("childrenRefs") or node.get("children_refs") or []))
            valid_children: List[int] = []
            children_incl_sum = 0.0
            next_path = visited_path | {node_idx}
            for ref in c_refs:
                if isinstance(ref, int) and 0 <= ref < len(pool) and ref not in next_path and isinstance(pool[ref], dict):
                    valid_children.append(ref)
                    children_incl_sum += _node_inclusive_time(pool[ref])

            self_ms = max(0.0, incl_ms - children_incl_sum)
            cls_name = str(node.get("className") or node.get("class_name") or "")
            meth_name = str(node.get("methodName") or node.get("method_name") or "")
            meth_desc = str(node.get("methodDesc") or node.get("method_desc") or "")
            raw_line = _safe_int(node.get("lineNumber", node.get("line_number")))
            line_num = raw_line if (raw_line is not None and raw_line > 0) else None

            src_name, layer, pkg_group, explicit_src = _classify_frame_source(
                cls_name, meth_name, meth_desc, line_num, class_sources, method_sources, line_sources
            )
            mkey = (tname, cls_name, meth_name, line_num)
            rec = method_agg.get(mkey)
            if rec is None:
                rec = {
                    "thread": tname,
                    "is_tick_thread": is_tick,
                    "thread_total_ms": t_total,
                    "class_name": cls_name,
                    "method_name": meth_name,
                    "line_number": line_num,
                    "source": src_name,
                    "package_group": pkg_group,
                    "layer": layer,
                    "self_time_ms": 0.0,
                    "inclusive_time_ms": 0.0,
                }
                method_agg[mkey] = rec
            rec["self_time_ms"] += self_ms
            pushed_method = False
            if mkey not in active_methods:
                rec["inclusive_time_ms"] += incl_ms
                active_methods.add(mkey)
                pushed_method = True

            pushed_plugin = False
            is_plugin_attr = layer == "plugin" or explicit_src
            if is_tick and is_plugin_attr and src_name:
                plugin_self_ms[src_name] = plugin_self_ms.get(src_name, 0.0) + self_ms
                if src_name not in active_plugins:
                    plugin_incl_ms[src_name] = plugin_incl_ms.get(src_name, 0.0) + incl_ms
                    active_plugins.add(src_name)
                    pushed_plugin = True

            for cref in valid_children:
                if total_nodes_decoded >= max_visits:
                    truncated_by_visit_budget = True
                    break
                _visit_flat(cref, next_path, depth + 1)

            if pushed_plugin:
                active_plugins.discard(src_name)
            if pushed_method:
                active_methods.discard(mkey)

        def _visit_legacy(node: Dict[str, Any], visited_ids: set[int], depth: int) -> None:
            nonlocal thread_node_count, total_nodes_decoded, truncated_by_visit_budget
            if total_nodes_decoded >= max_visits:
                truncated_by_visit_budget = True
                return
            nid = id(node)
            if depth > 512 or nid in visited_ids:
                return
            thread_node_count += 1
            total_nodes_decoded += 1

            incl_ms = _node_inclusive_time(node)
            raw_children = node.get("children") if isinstance(node.get("children"), list) else []
            next_ids = visited_ids | {nid}
            valid_children = [c for c in raw_children if isinstance(c, dict) and id(c) not in next_ids]
            children_incl_sum = sum(_node_inclusive_time(c) for c in valid_children)
            self_ms = max(0.0, incl_ms - children_incl_sum)

            cls_name = str(node.get("className") or node.get("class_name") or "")
            meth_name = str(node.get("methodName") or node.get("method_name") or "")
            meth_desc = str(node.get("methodDesc") or node.get("method_desc") or "")
            raw_line = _safe_int(node.get("lineNumber", node.get("line_number")))
            line_num = raw_line if (raw_line is not None and raw_line > 0) else None

            src_name, layer, pkg_group, explicit_src = _classify_frame_source(
                cls_name, meth_name, meth_desc, line_num, class_sources, method_sources, line_sources
            )
            mkey = (tname, cls_name, meth_name, line_num)
            rec = method_agg.get(mkey)
            if rec is None:
                rec = {
                    "thread": tname,
                    "is_tick_thread": is_tick,
                    "thread_total_ms": t_total,
                    "class_name": cls_name,
                    "method_name": meth_name,
                    "line_number": line_num,
                    "source": src_name,
                    "package_group": pkg_group,
                    "layer": layer,
                    "self_time_ms": 0.0,
                    "inclusive_time_ms": 0.0,
                }
                method_agg[mkey] = rec
            rec["self_time_ms"] += self_ms
            pushed_method = False
            if mkey not in active_methods:
                rec["inclusive_time_ms"] += incl_ms
                active_methods.add(mkey)
                pushed_method = True

            pushed_plugin = False
            is_plugin_attr = layer == "plugin" or explicit_src
            if is_tick and is_plugin_attr and src_name:
                plugin_self_ms[src_name] = plugin_self_ms.get(src_name, 0.0) + self_ms
                if src_name not in active_plugins:
                    plugin_incl_ms[src_name] = plugin_incl_ms.get(src_name, 0.0) + incl_ms
                    active_plugins.add(src_name)
                    pushed_plugin = True

            for child in valid_children:
                if total_nodes_decoded >= max_visits:
                    truncated_by_visit_budget = True
                    break
                _visit_legacy(child, next_ids, depth + 1)

            if pushed_plugin:
                active_plugins.discard(src_name)
            if pushed_method:
                active_methods.discard(mkey)

        if use_flat_pool:
            for ref in dict.fromkeys(root_refs):
                if total_nodes_decoded >= max_visits:
                    truncated_by_visit_budget = True
                    break
                if isinstance(ref, int):
                    _visit_flat(ref, set(), 0)
        else:
            for child in pool:
                if total_nodes_decoded >= max_visits:
                    truncated_by_visit_budget = True
                    break
                if isinstance(child, dict):
                    _visit_legacy(child, set(), 0)

        thread_summaries.append(
            {
                "name": tname,
                "is_tick_thread": is_tick,
                "total_time_ms": round(t_total, 2),
                "node_count": thread_node_count,
            }
        )

    def _format_method_rec(rec: Dict[str, Any]) -> Dict[str, Any]:
        t_tot = rec["thread_total_ms"]
        self_pct = (rec["self_time_ms"] / t_tot * 100.0) if t_tot > 0.0 else 0.0
        incl_pct = (rec["inclusive_time_ms"] / t_tot * 100.0) if t_tot > 0.0 else 0.0
        est_self_mspt = (
            round(rec["self_time_ms"] / number_of_ticks, 2)
            if sampler_mode == "EXECUTION" and number_of_ticks > 0
            else None
        )
        est_incl_mspt = (
            round(rec["inclusive_time_ms"] / number_of_ticks, 2)
            if sampler_mode == "EXECUTION" and number_of_ticks > 0
            else None
        )
        return {
            "thread": rec["thread"],
            "class_name": rec["class_name"],
            "method_name": rec["method_name"],
            "line_number": rec["line_number"],
            "source": rec["source"],
            "package_group": rec["package_group"],
            "layer": rec["layer"],
            "self_time_ms": round(rec["self_time_ms"], 2),
            "inclusive_time_ms": round(rec["inclusive_time_ms"], 2),
            "self_pct_of_thread": round(self_pct, 2),
            "inclusive_pct_of_thread": round(incl_pct, 2),
            "est_self_mspt": est_self_mspt,
            "est_inclusive_mspt": est_incl_mspt,
        }

    primary_method_recs = [r for r in method_agg.values() if r["is_tick_thread"]]
    ranking_pool = primary_method_recs if primary_method_recs else list(method_agg.values())
    top_self = [
        _format_method_rec(r)
        for r in sorted(ranking_pool, key=lambda x: (-x["self_time_ms"], -x["inclusive_time_ms"], x["class_name"]))[:15]
    ]
    top_inclusive = [
        _format_method_rec(r)
        for r in sorted(ranking_pool, key=lambda x: (-x["inclusive_time_ms"], -x["self_time_ms"], x["class_name"]))[:15]
    ]

    top_plugins: List[Dict[str, Any]] = []
    for src, incl_val in sorted(plugin_incl_ms.items(), key=lambda kv: (-kv[1], kv[0]))[:15]:
        pct_primary = (incl_val / primary_total_ms * 100.0) if primary_total_ms > 0.0 else 0.0
        est_mspt = (
            round(incl_val / number_of_ticks, 2)
            if sampler_mode == "EXECUTION" and number_of_ticks > 0
            else None
        )
        top_plugins.append(
            {
                "source": src,
                "inclusive_time_ms": round(incl_val, 2),
                "self_time_ms": round(plugin_self_ms.get(src, 0.0), 2),
                "pct_of_primary_threads": round(pct_primary, 2),
                "est_mspt": est_mspt,
            }
        )

    fg_bottlenecks: List[Dict[str, Any]] = []
    for pinfo in top_plugins:
        pct_p = pinfo["pct_of_primary_threads"]
        mspt_p = pinfo["est_mspt"]
        if pct_p >= 25.0 or (mspt_p is not None and mspt_p >= 10.0):
            sev = "CRITICAL" if (pct_p >= 40.0 or (mspt_p is not None and mspt_p >= 20.0)) else "WARN"
            mspt_note = f", ~{mspt_p:.2f}ms/tick" if mspt_p is not None else ""
            fg_bottlenecks.append(
                {
                    "rule_id": "SPARK-HOTSPOT",
                    "category": "hot_plugin",
                    "severity": sev,
                    "plugin": pinfo["source"],
                    "source": pinfo["source"],
                    "value": pct_p,
                    "est_mspt": mspt_p,
                    "message": (
                        f"[SPARK-HOTSPOT] Plugin '{pinfo['source']}' accounts for {pct_p:.2f}% of primary tick thread time"
                        f"{mspt_note}."
                    ),
                }
            )

    plugin_method_alerts = 0
    for m_item in top_self:
        if m_item["layer"] == "plugin" and (
            m_item["self_pct_of_thread"] >= 20.0
            or m_item["inclusive_pct_of_thread"] >= 25.0
            or (m_item["est_inclusive_mspt"] is not None and m_item["est_inclusive_mspt"] >= 10.0)
        ):
            if plugin_method_alerts < 5:
                sev = (
                    "CRITICAL"
                    if (m_item["self_pct_of_thread"] >= 35.0 or m_item["inclusive_pct_of_thread"] >= 40.0)
                    else "WARN"
                )
                fg_bottlenecks.append(
                    {
                        "rule_id": "SPARK-HOTSPOT",
                        "category": "spark_hotspot",
                        "severity": sev,
                        "thread": m_item["thread"],
                        "class_name": m_item["class_name"],
                        "method_name": m_item["method_name"],
                        "line_number": m_item["line_number"],
                        "source": m_item["source"],
                        "package_group": m_item["package_group"],
                        "self_pct_of_thread": m_item["self_pct_of_thread"],
                        "inclusive_pct_of_thread": m_item["inclusive_pct_of_thread"],
                        "est_self_mspt": m_item["est_self_mspt"],
                        "est_inclusive_mspt": m_item["est_inclusive_mspt"],
                        "value": max(m_item["self_pct_of_thread"], m_item["inclusive_pct_of_thread"]),
                        "message": (
                            f"[SPARK-HOTSPOT] {m_item['class_name']}.{m_item['method_name']} ({m_item['source']}) "
                            f"dominates '{m_item['thread']}' (self={m_item['self_pct_of_thread']:.2f}%, "
                            f"inclusive={m_item['inclusive_pct_of_thread']:.2f}%)."
                        ),
                    }
                )
                plugin_method_alerts += 1

    seen_blocking_io: set[Tuple[str, str, str, Optional[int]]] = set()
    for m_item in (*top_self, *top_inclusive):
        io_key = (m_item["thread"], m_item["class_name"], m_item["method_name"], m_item["line_number"])
        if io_key in seen_blocking_io:
            continue
        if (
            m_item["self_pct_of_thread"] >= 15.0 or m_item["inclusive_pct_of_thread"] >= 15.0
        ) and any(sig in m_item["class_name"] for sig in _BLOCKING_IO_SIGNATURES):
            seen_blocking_io.add(io_key)
            val_pct = max(m_item["self_pct_of_thread"], m_item["inclusive_pct_of_thread"])
            fg_bottlenecks.append(
                {
                    "rule_id": "SPARK-HOTSPOT",
                    "category": "main_thread_blocking_io",
                    "severity": "CRITICAL",
                    "thread": m_item["thread"],
                    "class_name": m_item["class_name"],
                    "method_name": m_item["method_name"],
                    "line_number": m_item["line_number"],
                    "source": m_item["source"],
                    "package_group": m_item["package_group"],
                    "self_pct_of_thread": m_item["self_pct_of_thread"],
                    "inclusive_pct_of_thread": m_item["inclusive_pct_of_thread"],
                    "value": val_pct,
                    "message": (
                        f"[SPARK-HOTSPOT] Synchronous blocking I/O in {m_item['class_name']}.{m_item['method_name']} "
                        f"consumes {m_item['self_pct_of_thread']:.2f}% self / "
                        f"{m_item['inclusive_pct_of_thread']:.2f}% inclusive time on '{m_item['thread']}'."
                    ),
                }
            )

    flamegraph_summary = {
        "sampler_mode": sampler_mode,
        "sampler_engine": sampler_engine,
        "interval_us": interval_us,
        "number_of_ticks": number_of_ticks,
        "time_window_count": time_window_count,
        "thread_count": len(thread_summaries),
        "primary_threads": primary_threads,
        "threads": thread_summaries,
        "top_hot_methods_self": top_self,
        "top_hot_methods_inclusive": top_inclusive,
        "top_plugins": top_plugins,
        "truncated_by_visit_budget": truncated_by_visit_budget,
    }
    return flamegraph_summary, top_self, fg_bottlenecks, total_nodes_decoded


def _analyze_spark_json(
    payload: Dict[str, Any],
    source_path: str,
    report_format: str = "spark_json",
) -> Dict[str, Any]:
    bottlenecks: List[Dict[str, Any]] = []
    tps_samples: List[float] = []
    mspt_samples: List[float] = []
    cpu_samples: List[float] = []
    memory_samples: List[float] = []
    gc_events: List[Dict[str, Any]] = []
    plugin_timings: List[Dict[str, Any]] = []
    malformed_fields: List[str] = []

    metadata_block = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}
    nested_pstats = metadata_block.get("platformStatistics") if isinstance(metadata_block.get("platformStatistics"), dict) else None
    nested_sstats = metadata_block.get("systemStatistics") if isinstance(metadata_block.get("systemStatistics"), dict) else None
    top_pstats = payload.get("platformStatistics") if isinstance(payload.get("platformStatistics"), dict) else None
    top_sstats = payload.get("systemStatistics") if isinstance(payload.get("systemStatistics"), dict) else None
    top_stats = payload.get("stats") if isinstance(payload.get("stats"), dict) else None
    stats = nested_pstats or top_pstats or top_stats or payload
    sys_stats = nested_sstats or top_sstats or {}

    tps_block = stats.get("tps")
    if isinstance(tps_block, dict):
        for k, v in tps_block.items():
            fval = _safe_float(v)
            if fval is None:
                if v is not None:
                    malformed_fields.append(f"tps.{k}")
                continue
            tps_samples.append(fval)
            if fval < 18.0:
                bottlenecks.append(
                    {
                        "category": "tps_drop",
                        "severity": "CRITICAL",
                        "metric": f"tps.{k}",
                        "value": round(fval, 2),
                        "message": f"Critical TPS drop in Spark summary ({k}={fval:.2f} < 18.0).",
                    }
                )
            elif fval < 19.5:
                bottlenecks.append(
                    {
                        "category": "tps_drop",
                        "severity": "WARN",
                        "metric": f"tps.{k}",
                        "value": round(fval, 2),
                        "message": f"TPS dip detected in Spark summary ({k}={fval:.2f} < 19.5).",
                    }
                )

    mspt_block = stats.get("mspt") or stats.get("tickDuration") or stats.get("tickDurations")
    if isinstance(mspt_block, dict):
        def _inspect_mspt(prefix: str, obj: Dict[str, Any]) -> None:
            for key, val in obj.items():
                label = f"{prefix}.{key}" if prefix else key
                if isinstance(val, dict):
                    _inspect_mspt(label, val)
                else:
                    fval = _safe_float(val)
                    if fval is None:
                        if val is not None:
                            malformed_fields.append(label)
                        continue
                    mspt_samples.append(fval)
                    if fval > 50.0:
                        bottlenecks.append(
                            {
                                "category": "mspt_spike",
                                "severity": "CRITICAL",
                                "metric": label,
                                "value": round(fval, 2),
                                "message": f"Critical MSPT spike ({label}={fval:.2f}ms > 50.0ms).",
                            }
                        )
                    elif fval > 40.0:
                        bottlenecks.append(
                            {
                                "category": "mspt_spike",
                                "severity": "WARN",
                                "metric": label,
                                "value": round(fval, 2),
                                "message": f"Elevated MSPT ({label}={fval:.2f}ms > 40.0ms).",
                            }
                        )

        _inspect_mspt("mspt", mspt_block)

    cpu_block = stats.get("cpu") or sys_stats.get("cpu")
    if isinstance(cpu_block, dict):
        for scope_name in ("processUsage", "systemUsage", "process", "system"):
            scope_data = cpu_block.get(scope_name)
            if not isinstance(scope_data, dict):
                continue
            for win_key, raw_val in scope_data.items():
                fval = _safe_float(raw_val)
                if fval is None:
                    if raw_val is not None:
                        malformed_fields.append(f"cpu.{scope_name}.{win_key}")
                    continue
                pct = fval * 100.0 if 0.0 <= fval <= 1.0 else fval
                cpu_samples.append(pct)
                if pct >= 95.0:
                    bottlenecks.append(
                        {
                            "category": "cpu_saturation",
                            "severity": "CRITICAL",
                            "metric": f"cpu.{scope_name}.{win_key}",
                            "value": round(pct, 2),
                            "message": f"Critical CPU saturation ({scope_name}.{win_key}={pct:.1f}% >= 95%).",
                        }
                    )
                elif pct >= 85.0:
                    bottlenecks.append(
                        {
                            "category": "cpu_saturation",
                            "severity": "WARN",
                            "metric": f"cpu.{scope_name}.{win_key}",
                            "value": round(pct, 2),
                            "message": f"High CPU usage ({scope_name}.{win_key}={pct:.1f}% >= 85%).",
                        }
                    )

    mem_block: Dict[str, Any] = {}
    if isinstance(sys_stats.get("memory"), dict):
        mem_block.update(sys_stats["memory"])
    if isinstance(stats.get("memory"), dict):
        mem_block.update(stats["memory"])
    if isinstance(mem_block, dict):
        for pool_name in ("heap", "physical"):
            pool_data = mem_block.get(pool_name)
            if not isinstance(pool_data, dict):
                continue
            used = _safe_float(pool_data.get("used"))
            cap = _safe_float(pool_data.get("max", pool_data.get("total")))
            if used is not None and cap is not None and cap > 0:
                pct = (used / cap) * 100.0
                memory_samples.append(pct)
                if pct >= 95.0:
                    bottlenecks.append(
                        {
                            "category": "memory_pressure",
                            "severity": "CRITICAL",
                            "metric": f"memory.{pool_name}",
                            "value": round(pct, 2),
                            "message": f"Critical {pool_name} memory pressure ({pct:.1f}% used >= 95%).",
                        }
                    )
                elif pct >= 85.0:
                    bottlenecks.append(
                        {
                            "category": "memory_pressure",
                            "severity": "WARN",
                            "metric": f"memory.{pool_name}",
                            "value": round(pct, 2),
                            "message": f"Elevated {pool_name} memory utilization ({pct:.1f}% used >= 85%).",
                        }
                    )

    gc_block = stats.get("gc") or stats.get("gcStatistics")
    if isinstance(gc_block, dict):
        for gc_name, gc_data in gc_block.items():
            if not isinstance(gc_data, dict):
                continue
            raw_avg = gc_data.get("avgTime", gc_data.get("avg_ms"))
            raw_max = gc_data.get("maxTime", gc_data.get("max_ms"))
            raw_count = gc_data.get("totalCount", gc_data.get("total", gc_data.get("count")))

            avg_ms = _safe_float(raw_avg)
            if raw_avg is not None and avg_ms is None:
                malformed_fields.append(f"gc.{gc_name}.avgTime")
            max_ms = _safe_float(raw_max)
            if raw_max is not None and max_ms is None:
                malformed_fields.append(f"gc.{gc_name}.maxTime")
            count = _safe_int(raw_count)
            if raw_count is not None and count is None:
                malformed_fields.append(f"gc.{gc_name}.totalCount")

            if avg_ms is None and max_ms is None and count is None:
                continue

            avg_val = avg_ms if avg_ms is not None else 0.0
            max_val = max_ms if max_ms is not None else avg_val
            cnt_val = count if count is not None else 0
            gc_events.append({"collector": gc_name, "count": cnt_val, "avg_ms": avg_val, "max_ms": max_val})
            if max_val >= 250.0 or avg_val >= 150.0:
                bottlenecks.append(
                    {
                        "category": "gc_pause",
                        "severity": "CRITICAL" if max_val >= 250.0 else "WARN",
                        "metric": f"gc.{gc_name}",
                        "value": round(max_val, 2),
                        "message": f"High GC pause in collector '{gc_name}' (avg={avg_val:.1f}ms, max={max_val:.1f}ms).",
                    }
                )
            elif avg_val >= 100.0:
                bottlenecks.append(
                    {
                        "category": "gc_pause",
                        "severity": "WARN",
                        "metric": f"gc.{gc_name}",
                        "value": round(avg_val, 2),
                        "message": f"Elevated average GC pause in '{gc_name}' ({avg_val:.1f}ms >= 100ms).",
                    }
                )

    plugins_block = (
        payload.get("pluginTimings")
        or payload.get("plugins")
        or metadata_block.get("pluginTimings")
        or stats.get("pluginTimings")
    )
    if isinstance(plugins_block, list):
        for entry in plugins_block:
            if isinstance(entry, dict) and "name" in entry and ("enable_ms" in entry or "ms" in entry):
                ms_val = _safe_float(entry.get("enable_ms", entry.get("ms")))
                if ms_val is None:
                    malformed_fields.append(f"plugin.{entry['name']}")
                    continue
                plugin_timings.append({"plugin": str(entry["name"]), "enable_ms": round(ms_val, 2), "source": "explicit"})

    flamegraph_summary, flamegraph_hotspots, fg_bottlenecks, fg_nodes_decoded = _analyze_spark_flamegraph(
        payload, metadata_block
    )
    bottlenecks.extend(fg_bottlenecks)

    total_samples = (
        len(tps_samples)
        + len(mspt_samples)
        + len(cpu_samples)
        + len(memory_samples)
        + len(gc_events)
        + len(plugin_timings)
        + fg_nodes_decoded
    )
    if total_samples == 0:
        overall = "NO_DATA"
        recommendations = ["No performance telemetry samples were found in the Spark payload."]
    else:
        overall = _compute_overall_perf_status(bottlenecks)
        recommendations = _build_perf_recommendations(bottlenecks, plugin_timings, watchdog_hints=[])

    report: Dict[str, Any] = {
        "source": source_path,
        "format": report_format,
        "status": overall,
        "metrics": {
            "tps_samples": len(tps_samples),
            "min_tps": round(min(tps_samples), 2) if tps_samples else None,
            "mspt_samples": len(mspt_samples),
            "max_mspt_ms": round(max(mspt_samples), 2) if mspt_samples else None,
            "cpu_samples": len(cpu_samples),
            "max_cpu_pct": round(max(cpu_samples), 2) if cpu_samples else None,
            "memory_samples": len(memory_samples),
            "max_memory_pct": round(max(memory_samples), 2) if memory_samples else None,
            "watchdog_stalls": 0,
            "tick_overruns": 0,
            "gc_pause_warnings": sum(1 for b in bottlenecks if b["category"] == "gc_pause"),
            "gc_collectors": gc_events,
            "boot_time_seconds": None,
            "plugin_startup_timings": sorted(plugin_timings, key=lambda x: x["enable_ms"], reverse=True)[:15],
            "malformed_fields": malformed_fields,
            "flamegraph_threads": flamegraph_summary["thread_count"] if flamegraph_summary else 0,
            "flamegraph_nodes": fg_nodes_decoded,
        },
        "flamegraph_hotspots": flamegraph_hotspots,
        "bottleneck_count": len(bottlenecks),
        "bottlenecks": bottlenecks,
        "recommendations": recommendations,
    }
    if flamegraph_summary is not None:
        report["flamegraph"] = flamegraph_summary
    return report


def _compute_overall_perf_status(bottlenecks: Sequence[Dict[str, Any]]) -> str:
    if any(b.get("severity") == "CRITICAL" for b in bottlenecks):
        return "CRITICAL"
    if any(b.get("severity") == "WARN" for b in bottlenecks):
        return "WARN"
    return "HEALTHY"


def _build_perf_recommendations(
    bottlenecks: Sequence[Dict[str, Any]],
    plugin_timings: Sequence[Dict[str, Any]],
    watchdog_hints: Sequence[str],
) -> List[str]:
    cats = {b["category"] for b in bottlenecks}
    recs: List[str] = []
    if "watchdog_stall" in cats:
        if any(h in ("sqlite", "hikari", "jdbc", "sql") for h in watchdog_hints):
            recs.append(
                "Move synchronous SQL/SQLite calls off the main or Folia region thread and enable SQLite WAL mode."
            )
        else:
            recs.append(
                "Inspect Paper Watchdog stack traces for synchronous I/O, chunk generation, or lock contention on the main thread."
            )
    if "gc_pause" in cats:
        recs.append(
            "Tune JVM GC flags: enforce -Xms == -Xmx, use Aikar G1GC flags for 4-12GB heaps or Generational ZGC for 16GB+ heaps."
        )
    if "cpu_saturation" in cats:
        recs.append(
            "Keep total Folia region, Moonrise chunk, Netty, and GC threads within 80% of available host CPU cores."
        )
    if "memory_pressure" in cats:
        recs.append(
            "Reduce entity/chunk retention or increase JVM heap allocation while staying within container memory headroom."
        )
    if "mspt_spike" in cats or "tps_drop" in cats or "tick_overrun" in cats:
        recs.append(
            "Reduce simulation-distance to 5-6, tighten spigot.yml entity-activation-range, and cap paper-world-defaults max-entity-collisions at 2."
        )
        recs.append(
            "Run '/spark profiler start --timeout 60' during peak load to isolate high-MSPT tick consumers."
        )
    slow_plugins = [
        p
        for p in plugin_timings
        if (
            p.get("enable_ms", 0) >= (2000.0 if p.get("precision") == "coarse_1s" else 500.0)
        )
    ]
    if slow_plugins:
        names = ", ".join(f"{p['plugin']} ({p['enable_ms']}ms)" for p in slow_plugins[:5])
        recs.append(
            f"Audit slow plugin startup paths ({names}) for blocking HTTP checks or unindexed startup queries."
        )
    if "main_thread_blocking_io" in cats:
        recs.append(
            "Offload synchronous SQL, socket, and file I/O detected in Spark flamegraph frames to async worker pools."
        )
    if "hot_plugin" in cats or "spark_hotspot" in cats:
        hot_names = []
        for b in bottlenecks:
            if b.get("category") in ("hot_plugin", "spark_hotspot"):
                src = b.get("source") or b.get("plugin")
                if src and src not in hot_names:
                    hot_names.append(str(src))
        if hot_names:
            recs.append(
                f"Profile and optimize dominant tick-thread plugin hotspots: {', '.join(hot_names[:5])}."
            )
    if not recs:
        recs.append("Server performance telemetry is within healthy 20.0 TPS / <40ms MSPT targets.")
    return recs


def _empty_no_data_report(source_path: str, report_format: str, reason: str, lines_scanned: int = 0) -> Dict[str, Any]:
    return {
        "source": source_path,
        "format": report_format,
        "lines_scanned": lines_scanned,
        "status": "NO_DATA",
        "metrics": {
            "tps_samples": 0,
            "min_tps": None,
            "mspt_samples": 0,
            "max_mspt_ms": None,
            "watchdog_stalls": 0,
            "watchdog_stack_hints": [],
            "tick_overruns": 0,
            "gc_pause_warnings": 0,
            "boot_time_seconds": None,
            "plugin_startup_timings": [],
        },
        "bottleneck_count": 0,
        "bottlenecks": [],
        "recommendations": [reason],
    }


def analyze_perf(input_path: Path) -> Dict[str, Any]:
    """Analyze Paper/Folia latest.log, Spark JSON, or gzipped .sparkprofile for performance bottlenecks."""
    if not input_path.is_file():
        raise FileNotFoundError(f"Log or Spark report file does not exist: {input_path}")

    if input_path.suffix.lower() == ".sparkprofile":
        raw_bytes = input_path.read_bytes()
        if not raw_bytes:
            return _empty_no_data_report(str(input_path), "spark_profile", "Empty .sparkprofile file (0 bytes).")
        decoded_pb = _decode_sparkprofile_bytes(raw_bytes)
        return _analyze_spark_json(decoded_pb, str(input_path), report_format="spark_profile")

    raw_text = input_path.read_text(encoding="utf-8", errors="replace")
    stripped = raw_text.lstrip()
    if not stripped:
        fmt = "spark_json" if input_path.suffix.lower() == ".json" else "server_log"
        return _empty_no_data_report(str(input_path), fmt, "Input file is empty; no telemetry samples found.")

    if stripped.startswith("{") or stripped.startswith("[") or input_path.suffix.lower() == ".json":
        try:
            parsed_json = json.loads(raw_text)
        except json.JSONDecodeError:
            if input_path.suffix.lower() == ".json":
                raise
        else:
            if isinstance(parsed_json, dict):
                return _analyze_spark_json(parsed_json, str(input_path))
            return _empty_no_data_report(
                str(input_path),
                "spark_json",
                f"Expected a JSON object for Spark telemetry, got {type(parsed_json).__name__}; no samples extracted.",
            )

    lines = raw_text.splitlines()
    bottlenecks: List[Dict[str, Any]] = []
    tps_samples: List[float] = []
    region_tps_samples: List[float] = []
    mspt_samples: List[float] = []
    watchdog_stalls = 0
    tick_overruns = 0
    gc_warnings = 0
    watchdog_hints: List[str] = []
    plugin_timings: List[Dict[str, Any]] = []
    boot_seconds: Optional[float] = None

    pending_plugin: Optional[Tuple[str, int, bool]] = None
    last_watchdog_line = -100
    expect_mspt_continuation = False

    def _record_mspt_values(nums: List[float], line_num: int, raw_line: str) -> None:
        for val in nums:
            mspt_samples.append(val)
        high = [v for v in nums if v > 40.0]
        if high:
            max_v = max(high)
            bottlenecks.append(
                {
                    "category": "mspt_spike",
                    "severity": "CRITICAL" if max_v > 50.0 else "WARN",
                    "line": line_num,
                    "value": round(max_v, 2),
                    "message": f"MSPT spike reached {max_v:.2f}ms (threshold > 40.0ms).",
                    "snippet": raw_line.strip()[:160],
                }
            )

    def _record_tps_values(nums: List[float], line_num: int, raw_line: str, is_region: bool = False) -> None:
        valid_nums = [v for v in nums if 0.0 <= v <= 20.5]
        for val in valid_nums:
            tps_samples.append(val)
            if is_region:
                region_tps_samples.append(val)
        low = [v for v in valid_nums if v < 19.5]
        if low:
            min_v = min(low)
            scope = "Folia region TPS" if is_region else "TPS"
            bottlenecks.append(
                {
                    "category": "tps_drop",
                    "severity": "CRITICAL" if min_v < 18.0 else "WARN",
                    "line": line_num,
                    "value": round(min_v, 2),
                    "message": f"{scope} dropped to {min_v:.2f} (threshold < 19.5).",
                    "snippet": raw_line.strip()[:160],
                }
            )

    for idx, line in enumerate(lines, start=1):
        ts_match = LOG_TIMESTAMP_RE.match(line)
        cur_ts_ms: Optional[int] = None
        cur_has_subsec = False
        if ts_match:
            cur_ts_ms, cur_has_subsec = _timestamp_to_ms(ts_match)
        msg_body = LOG_PREFIX_STRIP_RE.sub("", line).strip()

        # Handle Paper 2-line /mspt continuation line before other checks.
        if expect_mspt_continuation:
            expect_mspt_continuation = False
            if MSPT_VALUES_RE.search(msg_body):
                nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", msg_body)]
                if nums:
                    _record_mspt_values(nums, idx, line)
                    continue

        # Finish timestamp-delta timing for previous plugin enable line.
        if pending_plugin is not None and cur_ts_ms is not None and (
            "Enabling " in line or "Done (" in line or "Running delayed" in line
        ):
            prev_name, prev_ts, prev_subsec = pending_plugin
            delta = cur_ts_ms - prev_ts
            if 0 <= delta <= 600000:
                precision = "millisecond" if (prev_subsec and cur_has_subsec) else "coarse_1s"
                plugin_timings.append(
                    {
                        "plugin": prev_name,
                        "enable_ms": round(float(delta), 2),
                        "source": "timestamp_delta",
                        "precision": precision,
                    }
                )
            pending_plugin = None

        done_m = SERVER_DONE_RE.search(line)
        if done_m:
            boot_seconds = float(done_m.group(1))

        en_m = PLUGIN_ENABLE_RE.search(line)
        if en_m:
            pname = en_m.group(2)
            if en_m.group(4):
                dur = float(en_m.group(4))
                unit = (en_m.group(5) or "ms").lower()
                dur_ms = dur * 1000.0 if unit.startswith("s") else dur
                plugin_timings.append(
                    {
                        "plugin": pname,
                        "enable_ms": round(dur_ms, 2),
                        "source": "explicit",
                        "precision": "millisecond",
                    }
                )
            elif cur_ts_ms is not None:
                pending_plugin = (pname, cur_ts_ms, cur_has_subsec)
        else:
            p_done = PLUGIN_DONE_TIMING_RE.search(line)
            if p_done:
                dur = float(p_done.group(2))
                unit = p_done.group(3).lower()
                dur_ms = dur * 1000.0 if unit.startswith("s") else dur
                plugin_timings.append(
                    {
                        "plugin": p_done.group(1),
                        "enable_ms": round(dur_ms, 2),
                        "source": "explicit",
                        "precision": "millisecond",
                    }
                )

        tps_m = TPS_LINE_RE.search(msg_body)
        if tps_m:
            nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", tps_m.group(1))]
            _record_tps_values(nums, idx, line, is_region=False)
        else:
            ftps_m = FOLIA_REGION_TPS_RE.search(msg_body)
            if ftps_m:
                nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", ftps_m.group(1))]
                _record_tps_values(nums, idx, line, is_region=True)
            else:
                finline_m = FOLIA_REGION_INLINE_RE.search(msg_body)
                if finline_m:
                    _record_tps_values([float(finline_m.group(1))], idx, line, is_region=True)
                    if finline_m.group(2):
                        _record_mspt_values([float(finline_m.group(2))], idx, line)

        if MSPT_HEADER_RE.search(msg_body):
            expect_mspt_continuation = True
        else:
            mspt_m = MSPT_LINE_RE.search(msg_body)
            if mspt_m:
                nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", mspt_m.group(1))]
                if nums:
                    _record_mspt_values(nums, idx, line)

        cku_m = CANT_KEEP_UP_RE.search(line)
        if cku_m:
            behind_ms = int(cku_m.group(1))
            behind_ticks = int(cku_m.group(2))
            tick_overruns += 1
            bottlenecks.append(
                {
                    "category": "tick_overrun",
                    "severity": "CRITICAL" if behind_ms >= 5000 else "WARN",
                    "line": idx,
                    "value": behind_ms,
                    "ticks_behind": behind_ticks,
                    "message": f"Server tick loop fell {behind_ms}ms ({behind_ticks} ticks) behind.",
                    "snippet": line.strip()[:160],
                }
            )

        wd_m = WATCHDOG_RE.search(line)
        if wd_m and (idx - last_watchdog_line) > 5:
            last_watchdog_line = idx
            secs = int(wd_m.group(1)) if wd_m.group(1) else 10
            watchdog_stalls += 1
            window = "\n".join(lines[idx : min(len(lines), idx + 12)]).lower()
            for token in ("sqlite", "hikari", "jdbc", "worldguard", "netty", "chunk"):
                if token in window and token not in watchdog_hints:
                    watchdog_hints.append(token)
            bottlenecks.append(
                {
                    "category": "watchdog_stall",
                    "severity": "CRITICAL" if secs >= 15 else "WARN",
                    "line": idx,
                    "value": secs,
                    "message": f"Watchdog stall detected ({secs}s unresponsive).",
                    "snippet": line.strip()[:160],
                }
            )

        gc_m = GC_PAUSE_RE.search(line)
        if gc_m:
            dur_ms = _parse_duration_ms(line)
            gc_kind = gc_m.group(1)
            if dur_ms is None or dur_ms >= 100.0 or "stall" in gc_kind.lower() or "full" in gc_kind.lower():
                gc_warnings += 1
                sev = (
                    "CRITICAL"
                    if (
                        (dur_ms is not None and dur_ms >= 250.0)
                        or "stall" in gc_kind.lower()
                        or "full" in gc_kind.lower()
                    )
                    else "WARN"
                )
                bottlenecks.append(
                    {
                        "category": "gc_pause",
                        "severity": sev,
                        "line": idx,
                        "value": round(dur_ms, 2) if dur_ms is not None else None,
                        "gc_event": gc_kind,
                        "message": f"GC pause warning ({gc_kind}" + (f", {dur_ms:.1f}ms)." if dur_ms is not None else ")."),
                        "snippet": line.strip()[:160],
                    }
                )

    # Deduplicate plugin timings preferring explicit timings or higher duration.
    merged_plugins: Dict[str, Dict[str, Any]] = {}
    for entry in plugin_timings:
        pname = entry["plugin"]
        prev = merged_plugins.get(pname)
        if prev is None:
            merged_plugins[pname] = entry
        elif entry["source"] == "explicit" and prev["source"] != "explicit":
            merged_plugins[pname] = entry
        elif entry["source"] == prev["source"] and entry["enable_ms"] > prev["enable_ms"]:
            merged_plugins[pname] = entry
    sorted_plugins = sorted(merged_plugins.values(), key=lambda x: x["enable_ms"], reverse=True)

    for p in sorted_plugins:
        is_coarse = p.get("source") == "timestamp_delta" and p.get("precision") == "coarse_1s"
        warn_thresh = 2000.0 if is_coarse else 500.0
        crit_thresh = 4000.0 if is_coarse else 2000.0
        if p["enable_ms"] >= warn_thresh:
            bottlenecks.append(
                {
                    "category": "slow_plugin_startup",
                    "severity": "CRITICAL" if p["enable_ms"] >= crit_thresh else "WARN",
                    "plugin": p["plugin"],
                    "value": p["enable_ms"],
                    "source": p.get("source"),
                    "message": f"Slow plugin startup: {p['plugin']} took {p['enable_ms']:.1f}ms.",
                }
            )

    telemetry_signals = (
        len(tps_samples)
        + len(mspt_samples)
        + watchdog_stalls
        + tick_overruns
        + gc_warnings
        + len(sorted_plugins)
        + (1 if boot_seconds is not None else 0)
    )
    if telemetry_signals == 0:
        return _empty_no_data_report(
            str(input_path),
            "server_log",
            "No Minecraft server telemetry or log signatures were detected in the input.",
            lines_scanned=len(lines),
        )

    recommendations = _build_perf_recommendations(bottlenecks, sorted_plugins, watchdog_hints)
    overall = _compute_overall_perf_status(bottlenecks)

    return {
        "source": str(input_path),
        "format": "server_log",
        "lines_scanned": len(lines),
        "status": overall,
        "metrics": {
            "tps_samples": len(tps_samples),
            "region_tps_samples": len(region_tps_samples),
            "min_tps": round(min(tps_samples), 2) if tps_samples else None,
            "mspt_samples": len(mspt_samples),
            "max_mspt_ms": round(max(mspt_samples), 2) if mspt_samples else None,
            "watchdog_stalls": watchdog_stalls,
            "watchdog_stack_hints": watchdog_hints,
            "tick_overruns": tick_overruns,
            "gc_pause_warnings": gc_warnings,
            "boot_time_seconds": boot_seconds,
            "plugin_startup_timings": sorted_plugins[:15],
        },
        "bottleneck_count": len(bottlenecks),
        "bottlenecks": bottlenecks,
        "recommendations": recommendations,
    }


def _perf_exit_code(status: str, fail_on: str) -> int:
    if fail_on == "none":
        return 0
    if fail_on == "critical":
        return 1 if status == "CRITICAL" else 0
    if fail_on == "warn":
        return 1 if status in ("WARN", "CRITICAL") else 0
    if fail_on == "no-data":
        return 1 if status == "NO_DATA" else 0
    return 0


# ---------------------------------------------------------------------------
# CLI Argument Parser and Entrypoint
# ---------------------------------------------------------------------------


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni-factory server",
        description=(
            "OmniSMP server engineering CLI: Anvil MCA inspection/export, Sponge v3 & Litematica schematics, "
            "Paper/Purpur/Folia tuning, multi-source dependency resolution, ops provisioning, and performance diagnostics."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_mca = sub.add_parser("inspect-mca", help="Inspect Anvil .mca region files and optionally export voxel volumes.")
    p_mca.add_argument("region_path", help="Path to a .mca file, a region/ directory, or a world directory.")
    p_mca.add_argument("--center", nargs=2, type=int, default=[0, 0], metavar=("X", "Z"), help="Horizontal center X Z (default: 0 0).")
    p_mca.add_argument("--radius", type=int, default=32, help="Horizontal radius in blocks around center (default: 32).")
    p_mca.add_argument("--y-min", type=int, default=-64, help="Minimum Y block coordinate (default: -64).")
    p_mca.add_argument("--y-max", type=int, default=319, help="Maximum Y block coordinate (default: 319).")
    p_mca.add_argument("--top-blocks", type=int, default=50, help="Number of top block types in summary table (default: 50).")
    p_mca.add_argument("--include-properties", action="store_true", help="Include full blockstate properties in palette keys.")
    p_mca.add_argument("--voxel-out", help="Optional voxel volume export path (.npz or .json).")
    p_mca.add_argument("--compact", action="store_true", help="Omit per-column heightmap dictionary from JSON output.")
    p_mca.add_argument("--allow-corrupt", action="store_true", help="Return exit code 0 even if corrupted regions/chunks are detected.")
    p_mca.add_argument("--out", help="Optional output JSON report path (prints JSON to stdout when omitted).")

    p_emca = sub.add_parser("export-mca", help="Extract an Anvil .mca region bounding box directly to .schem or .litematic.")
    p_emca.add_argument("region_path", help="Path to a .mca file, a region/ directory, or a world directory.")
    p_emca.add_argument("--out", required=True, help="Destination .schem or .litematic path.")
    p_emca.add_argument("--center", nargs=2, type=int, default=[0, 0], metavar=("X", "Z"), help="Horizontal center X Z (default: 0 0).")
    p_emca.add_argument("--radius", type=int, default=16, help="Horizontal radius in blocks around center (default: 16).")
    p_emca.add_argument("--y-min", type=int, default=0, help="Minimum Y block coordinate (default: 0).")
    p_emca.add_argument("--y-max", type=int, default=128, help="Maximum Y block coordinate (default: 128).")
    p_emca.add_argument("--name", default="OmniSMP Export", help="Schematic metadata Name field.")
    p_emca.add_argument("--author", default="OmniSMP", help="Schematic metadata Author field.")
    p_emca.add_argument("--region-name", default="Main", help="Region name for .litematic output (default: Main).")

    p_pmca = sub.add_parser(
        "patch-mca",
        help="Patch blocks, delete chunks, recompress (zlib/lz4), or compact Anvil .mca region files atomically.",
    )
    p_pmca.add_argument("region_path", help="Path to a .mca file, a region/ directory, or a world directory.")
    p_pmca.add_argument(
        "--replace",
        action="append",
        default=[],
        metavar="OLD=NEW",
        help="Replace block state OLD with NEW (repeatable, e.g. minecraft:barrier=minecraft:air).",
    )
    p_pmca.add_argument(
        "--box",
        nargs=6,
        type=int,
        metavar=("X1", "Y1", "Z1", "X2", "Y2", "Z2"),
        help="Optional inclusive world bounding box for --replace and --fill.",
    )
    p_pmca.add_argument(
        "--fill",
        metavar="BLOCK_STATE",
        help="Fill all blocks inside --box with BLOCK_STATE (requires --box).",
    )
    p_pmca.add_argument(
        "--set",
        dest="set_blocks",
        action="append",
        nargs=4,
        default=[],
        metavar=("X", "Y", "Z", "BLOCK_STATE"),
        help="Set a single block at world coordinates X Y Z to BLOCK_STATE (repeatable).",
    )
    p_pmca.add_argument(
        "--delete-chunk",
        action="append",
        nargs=2,
        type=int,
        default=[],
        metavar=("CX", "CZ"),
        help="Delete chunk (CX, CZ) from its region file (repeatable).",
    )
    p_pmca.add_argument(
        "--compression",
        default="keep",
        choices=("keep", "zlib", "lz4"),
        help="Target chunk compression codec (default: keep).",
    )
    p_pmca.add_argument(
        "--compact",
        action="store_true",
        help="Repack active chunk sectors contiguously from sector 2 to reclaim free space.",
    )
    p_pmca.add_argument("--y-min", type=int, help="Optional minimum Y coordinate for --replace.")
    p_pmca.add_argument("--y-max", type=int, help="Optional maximum Y coordinate for --replace.")
    p_pmca.add_argument("--dry-run", action="store_true", help="Compute patch summary without writing to disk.")
    p_pmca.add_argument("--out", help="Optional JSON report output path.")

    p_bschem = sub.add_parser("build-schem", help="Generate a valid Sponge Schematic v3 (.schem) from a built-in preset.")
    p_bschem.add_argument("--out", required=True, help="Output .schem file path.")
    p_bschem.add_argument("--preset", required=True, choices=("spawn_pedestal", "arena_pillar"), help="Structure preset.")
    p_bschem.add_argument("--data-version", type=int, default=4189, help="Minecraft DataVersion integer (default: 4189).")
    p_bschem.add_argument("--author", default="OmniSMP", help="Metadata author field (default: OmniSMP).")

    p_ischem = sub.add_parser("inspect-schem", help="Parse and round-trip verify a Sponge Schematic (.schem) file.")
    p_ischem.add_argument("schem_path", help="Path to .schem file.")
    p_ischem.add_argument("--out", help="Optional JSON report path.")

    p_conv = sub.add_parser("convert-schem", help="Convert losslessly between Sponge .schem and Litematica .litematic.")
    p_conv.add_argument("src_path", help="Source .schem or .litematic file path.")
    p_conv.add_argument("--out", required=True, help="Destination .litematic or .schem file path.")
    p_conv.add_argument("--region-name", default="Main", help="Region name when writing .litematic (default: Main).")

    p_tune = sub.add_parser("tune-server", help="Generate production-tuned server configs and Java 21/25 start.sh.")
    p_tune.add_argument("--platform", required=True, choices=("paper", "purpur", "folia"), help="Server engine.")
    p_tune.add_argument("--mc", required=True, help="Minecraft version (e.g. 1.21.4, 1.21.11, 26.3).")
    p_tune.add_argument("--ram-gb", required=True, type=int, help="Allocated JVM heap size in GB (1-256).")
    p_tune.add_argument("--out", required=True, help="Destination server directory.")
    p_tune.add_argument("--proxy", default="none", choices=("none", "velocity"), help="Proxy topology (default: none).")
    p_tune.add_argument("--profile", default="smp", choices=("smp", "skyblock", "hub"), help="Gameplay profile (default: smp).")
    p_tune.add_argument("--java-version", type=int, choices=(21, 25), help="Override target Java major version.")
    p_tune.add_argument("--cpu-cores", type=int, help="Host/container CPU core count for 80%%-budget thread sizing.")
    p_tune.add_argument("--max-players", type=int, default=100, help="Maximum player slots in server.properties (default: 100).")
    p_tune.add_argument("--velocity-secret", help="Explicit Velocity modern forwarding secret (auto-generates 32-char secret when omitted).")
    p_tune.add_argument("--merge", action="store_true", help="Non-destructively deep-merge into existing YAML and server.properties files.")

    p_deps = sub.add_parser("resolve-deps", help="Resolve live server engine and multi-source plugin downloads and hashes.")
    p_deps.add_argument("--mc", required=True, help="Target Minecraft version (e.g. 26.3).")
    p_deps.add_argument("--platform", required=True, choices=("paper", "purpur", "folia"), help="Target server platform.")
    p_deps.add_argument(
        "--plugins",
        default=",".join(DEFAULT_MODRINTH_PLUGINS),
        help=f"Comma-separated plugin slugs/names or github:owner/repo (default: {','.join(DEFAULT_MODRINTH_PLUGINS)}).",
    )
    p_deps.add_argument("--ram-gb", type=int, default=4, help="Heap size in GB for recommended JVM flags (default: 4).")
    p_deps.add_argument("--download", help="Optional plugins directory to download and SHA256/SHA512-verify resolved JARs.")
    p_deps.add_argument(
        "--include-engine",
        action="store_true",
        help="Also download and checksum-verify the resolved Paper/Purpur/Folia server engine JAR (requires --download).",
    )
    p_deps.add_argument(
        "--engine-dir",
        help="Optional destination directory for the engine JAR (defaults to parent of --download if named 'plugins', else --download).",
    )
    p_deps.add_argument("--lockfile", help="Optional path to write deterministic omni-lock.json lockfile.")
    p_deps.add_argument("--out", help="Optional JSON output path.")

    p_ops = sub.add_parser(
        "provision-ops",
        help="Generate declarative LuckPerms groups/tracks, WorldGuard regions, and FancyHolograms spawn leaderboards.",
    )
    p_ops.add_argument("--preset", required=True, choices=("horizon", "obsidian", "custom"), help="Server ops preset.")
    p_ops.add_argument("--out", required=True, help="Output server directory.")
    p_ops.add_argument("--world", default="world", help="Primary world name for WorldGuard and holograms (default: world).")
    p_ops.add_argument("--world-inspect", help="Optional inspect-mca JSON report to anchor regions and holograms to real terrain Y.")
    p_ops.add_argument("--spawn-y", type=float, help="Optional explicit spawn surface Y elevation override.")

    p_perf = sub.add_parser(
        "analyze-perf",
        help="Analyze Paper/Folia latest.log, Spark JSON, or .sparkprofile for TPS/MSPT/Watchdog/GC bottlenecks.",
    )
    p_perf.add_argument("log_or_spark", help="Path to latest.log, Spark JSON, or .sparkprofile file.")
    p_perf.add_argument(
        "--fail-on",
        default="none",
        choices=("none", "warn", "critical", "no-data"),
        help="Return non-zero exit code 1 when report status matches threshold (default: none).",
    )
    p_perf.add_argument("--out", help="Optional JSON report output path.")

    p_blit = sub.add_parser(
        "build-litematic",
        help="Generate a Litematica (.litematic) file using the spanning 64-bit bit-array codec.",
    )
    p_blit.add_argument("--out", required=True, help="Output .litematic file path.")
    p_blit.add_argument("--preset", required=True, choices=("spawn_pedestal", "arena_pillar"), help="Structure preset.")
    p_blit.add_argument("--data-version", type=int, default=4189, help="Minecraft DataVersion integer (default: 4189).")
    p_blit.add_argument("--author", default="OmniSMP", help="Metadata author field (default: OmniSMP).")
    p_blit.add_argument("--region-name", default="Main", help="Region name inside Regions compound (default: Main).")

    p_ilit = sub.add_parser(
        "inspect-litematic",
        help="Parse and round-trip verify a Litematica (.litematic) file.",
    )
    p_ilit.add_argument("litematic_path", help="Path to .litematic file.")
    p_ilit.add_argument("--out", help="Optional JSON report output path.")

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "inspect-mca":
            report = inspect_mca(
                region_path=args.region_path,
                center=(args.center[0], args.center[1]),
                radius=args.radius,
                y_min=args.y_min,
                y_max=args.y_max,
                include_properties=args.include_properties,
                top_blocks=args.top_blocks,
                voxel_out=args.voxel_out,
                include_heightmap=not args.compact,
            )
            serialized = json.dumps(report, indent=2) + "\n"
            st = report["stats"]
            if args.out:
                out_path = Path(args.out)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(serialized, encoding="utf-8")
                print(
                    f"[omni_server:inspect-mca] source={report['source']} "
                    f"chunks={st['chunks_inspected']} sections={st['sections_inspected']} "
                    f"non_air={st['total_non_air_blocks']} unique_blocks={st['unique_non_air_blocks']} "
                    f"corrupted={st['corrupted_count']} heightmap_cols={st['heightmap_columns']} "
                    f"elapsed={st['elapsed_seconds']}s -> {out_path}"
                )
            else:
                print(serialized, end="")
            if st["corrupted_count"] > 0 and not args.allow_corrupt:
                return 1
            return 0

        if args.command == "export-mca":
            result = export_mca_to_schematic(
                region_path=args.region_path,
                out_path=Path(args.out),
                center=(args.center[0], args.center[1]),
                radius=args.radius,
                y_min=args.y_min,
                y_max=args.y_max,
                name=args.name,
                author=args.author,
                region_name=args.region_name,
            )
            print(json.dumps(result, indent=2))
            return 0 if result["valid"] else 1

        if args.command == "patch-mca":
            replace_map: Dict[str, str] = {}
            for spec in args.replace:
                old_b, new_b = _split_replace_spec(spec)
                replace_map[old_b] = new_b
            set_list: List[Tuple[int, int, int, str]] = []
            for raw_x, raw_y, raw_z, raw_state in args.set_blocks:
                set_list.append((int(raw_x), int(raw_y), int(raw_z), str(raw_state)))
            del_list = [(int(cx), int(cz)) for cx, cz in args.delete_chunk]
            box_tuple = tuple(int(v) for v in args.box) if args.box is not None else None
            report = patch_mca(
                region_path=args.region_path,
                replace=replace_map,
                box=box_tuple,  # type: ignore[arg-type]
                fill_block=args.fill,
                set_blocks=set_list,
                delete_chunks=del_list,
                compression=args.compression,
                compact=args.compact,
                y_min=args.y_min,
                y_max=args.y_max,
                dry_run=args.dry_run,
            )
            serialized = json.dumps(report, indent=2) + "\n"
            if args.out:
                out_path = Path(args.out)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(serialized, encoding="utf-8")
            print(serialized, end="")
            return 0

        if args.command == "build-schem":
            schem = build_preset_schematic(
                preset=args.preset,
                data_version=args.data_version,
                author=args.author,
            )
            out_path = save_schem_v3(schem, Path(args.out))
            verify = inspect_schem(out_path)
            print(
                f"[omni_server:build-schem] preset={args.preset} dims={schem.width}x{schem.height}x{schem.length} "
                f"palette={verify['palette_size']} non_air={verify['non_air_blocks']} "
                f"bytes={verify['file_size_bytes']} valid={verify['valid']} -> {out_path}"
            )
            return 0 if verify["valid"] else 1

        if args.command == "inspect-schem":
            report = inspect_schem(Path(args.schem_path))
            if args.out:
                out_path = Path(args.out)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            print(json.dumps(report, indent=2))
            return 0 if report["valid"] else 1

        if args.command == "convert-schem":
            result = convert_schematic(
                src_path=Path(args.src_path),
                dst_path=Path(args.out),
                region_name=args.region_name,
            )
            print(json.dumps(result, indent=2))
            return 0 if result["valid"] else 1

        if args.command == "tune-server":
            result = tune_server(
                platform=args.platform,
                mc_version=args.mc,
                ram_gb=args.ram_gb,
                out_dir=Path(args.out),
                proxy=args.proxy,
                profile=args.profile,
                java_version=args.java_version,
                cpu_cores=args.cpu_cores,
                max_players=args.max_players,
                velocity_secret=args.velocity_secret,
                merge=args.merge,
            )
            print(json.dumps(result, indent=2))
            return 0

        if args.command == "resolve-deps":
            plugin_list = [p.strip() for p in args.plugins.split(",") if p.strip()]
            result = resolve_deps(
                mc_version=args.mc,
                platform=args.platform,
                plugins=plugin_list,
                ram_gb=args.ram_gb,
                download_dir=Path(args.download) if args.download else None,
                lockfile_path=Path(args.lockfile) if args.lockfile else None,
                include_engine=args.include_engine,
                engine_dir=Path(args.engine_dir) if args.engine_dir else None,
            )
            serialized = json.dumps(result, indent=2) + "\n"
            if args.out:
                out_path = Path(args.out)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(serialized, encoding="utf-8")
            print(serialized, end="")
            return 0 if result["summary"]["all_resolved"] else 1

        if args.command == "provision-ops":
            result = provision_ops(
                preset=args.preset,
                out_dir=Path(args.out),
                world_name=args.world,
                world_inspect=Path(args.world_inspect) if args.world_inspect else None,
                spawn_y=args.spawn_y,
            )
            print(json.dumps(result, indent=2))
            return 0

        if args.command == "analyze-perf":
            report = analyze_perf(Path(args.log_or_spark))
            serialized = json.dumps(report, indent=2) + "\n"
            if args.out:
                out_path = Path(args.out)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(serialized, encoding="utf-8")
            print(serialized, end="")
            return _perf_exit_code(report["status"], args.fail_on)

        if args.command == "build-litematic":
            schem = build_preset_schematic(
                preset=args.preset,
                data_version=args.data_version,
                author=args.author,
            )
            out_path = save_litematic(schem, Path(args.out), region_name=args.region_name)
            verify = inspect_litematic(out_path)
            print(
                f"[omni_server:build-litematic] preset={args.preset} dims={schem.width}x{schem.height}x{schem.length} "
                f"regions={verify['region_count']} non_air={verify['total_non_air_blocks']} "
                f"bytes={verify['file_size_bytes']} valid={verify['valid']} -> {out_path}"
            )
            return 0 if verify["valid"] else 1

        if args.command == "inspect-litematic":
            report = inspect_litematic(Path(args.litematic_path))
            serialized = json.dumps(report, indent=2) + "\n"
            if args.out:
                out_path = Path(args.out)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(serialized, encoding="utf-8")
            print(serialized, end="")
            return 0 if report["valid"] else 1

    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    return 0


if __name__ == "__main__":
    sys.exit(main())
