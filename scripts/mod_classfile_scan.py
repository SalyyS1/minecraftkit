"""Class-file facts needed by the mod jar inspector: referenced types and annotations.

Builds on ``java_classfile`` (constant pool + attribute reader) and adds what the
API catalog parser does not keep: every type referenced by the constant pool and
member descriptors, plus class- and method-level annotations with their element
values (needed for @Mixin targets, injector ``method`` strings, @Mod, and side
markers such as @Environment / @OnlyIn / @EventBusSubscriber).
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass, field
from typing import Any

from java_classfile import ClassFormatError, ConstantPool, Reader, _attributes, _constant_pool

DESCRIPTOR_TYPE = re.compile(r"L([A-Za-z0-9_$/]+)[;<]")
ANNOTATION_ATTRS = ("RuntimeInvisibleAnnotations", "RuntimeVisibleAnnotations")


@dataclass
class ScannedClass:
    name: str  # internal form, e.g. com/example/Foo
    major: int
    access: int = 0
    refs: set[str] = field(default_factory=set)
    annotations: dict[str, dict[str, Any]] = field(default_factory=dict)
    methods: list[tuple[str, str, dict[str, dict[str, Any]]]] = field(default_factory=list)


def _element_value(reader: Reader, pool: ConstantPool) -> Any:
    tag = chr(reader.u1())
    if tag == "s":
        return pool.utf8(reader.u2())
    if tag in "BCDFIJSZ":
        return pool.literal(reader.u2())
    if tag == "e":
        type_name = pool.utf8(reader.u2())
        return {"enum": type_name, "value": pool.utf8(reader.u2())}
    if tag == "c":
        return {"class": pool.utf8(reader.u2())}
    if tag == "@":
        return _annotation(reader, pool)[1]
    if tag == "[":
        return [_element_value(reader, pool) for _ in range(reader.u2())]
    raise ClassFormatError(f"Unknown annotation element tag {tag!r}")


def _annotation(reader: Reader, pool: ConstantPool) -> tuple[str, dict[str, Any]]:
    type_descriptor = pool.utf8(reader.u2())
    values: dict[str, Any] = {}
    for _ in range(reader.u2()):
        name = pool.utf8(reader.u2())
        values[name] = _element_value(reader, pool)
    return type_descriptor, values


def _annotations(attrs: dict[str, list[bytes]], pool: ConstantPool) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for attr in ANNOTATION_ATTRS:
        for payload in attrs.get(attr, []):
            reader = Reader(payload)
            for _ in range(reader.u2()):
                descriptor, values = _annotation(reader, pool)
                found[descriptor] = values
    return found


def _descriptor_refs(descriptor: str) -> set[str]:
    return set(DESCRIPTOR_TYPE.findall(descriptor))


def scan_class(data: bytes) -> ScannedClass:
    reader = Reader(data)
    if reader.u4() != 0xCAFEBABE:
        raise ClassFormatError("Invalid class magic")
    reader.u2()
    major = reader.u2()
    pool = _constant_pool(reader)
    access = reader.u2()
    this_index = reader.u2()
    reader.u2()  # super (also present as a CONSTANT_Class entry)
    name = pool.utf8(pool.item(this_index)[1])
    scanned = ScannedClass(name=name, major=major, access=access)
    for value in pool.values:
        if not isinstance(value, tuple):
            continue
        if value[0] == "class":
            ref = pool.utf8(value[1])
            if ref.startswith("["):
                scanned.refs |= _descriptor_refs(ref)
            else:
                scanned.refs.add(ref)
        elif value[0] == "name_type":
            scanned.refs |= _descriptor_refs(pool.utf8(value[2]))
    for _ in range(reader.u2()):  # interfaces
        reader.u2()
    for _ in range(reader.u2()):  # fields
        reader.u2()
        reader.u2()
        scanned.refs |= _descriptor_refs(pool.utf8(reader.u2()))
        _attributes(reader, pool)
    for _ in range(reader.u2()):  # methods
        reader.u2()
        method_name = pool.utf8(reader.u2())
        descriptor = pool.utf8(reader.u2())
        scanned.refs |= _descriptor_refs(descriptor)
        attrs = _attributes(reader, pool)
        scanned.methods.append((method_name, descriptor, _annotations(attrs, pool)))
    scanned.annotations = _annotations(_attributes(reader, pool), pool)
    scanned.refs.discard(name)
    return scanned


def declared_methods(data: bytes) -> set[str]:
    """Names of methods declared by a class (used for injector target checks)."""
    return {method_name for method_name, _, _ in scan_class(data).methods}


def safe_scan(data: bytes) -> ScannedClass | None:
    try:
        return scan_class(data)
    except (ClassFormatError, struct.error, IndexError, UnicodeDecodeError, TypeError):
        return None
