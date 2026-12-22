"""Shared rules for every MCP tool call: argument checks, readable errors and bounded output.

``mcp_server.py`` applies these to all tools, so individual engines do not repeat them:

* ``check_arguments`` compares the call with the tool's published JSON schema and names the
  argument that is wrong, before any engine code runs.
* ``describe_exception`` / ``describe_failure_text`` turn Python and socket errors into sentences.
* ``finish_text`` marks failed results as errors and shortens results that are too long to read.
"""

from __future__ import annotations

import difflib
import json
import re
import subprocess
import traceback
from pathlib import Path
from typing import Any

MAX_TEXT_BYTES = 100_000
INTERNAL_ERROR_PREFIX = "Internal error in this tool"

PIP_PACKAGES = {
    "PIL": "pillow",
    "yaml": "pyyaml",
    "numpy": "numpy",
    "nbtlib": "nbtlib",
    "lz4": "lz4",
    "httpx": "httpx",
    "paramiko": "paramiko",
}


class ArgumentError(ValueError):
    """The caller passed arguments that do not fit the tool's schema."""


# --------------------------------------------------------------------------- arguments

_KINDS = {
    "string": "text",
    "integer": "a whole number",
    "number": "a number",
    "boolean": "true or false",
    "array": "a list",
    "object": "a JSON object",
}


def _shown(value: Any) -> str:
    text = json.dumps(value, ensure_ascii=False, default=str)
    return text if len(text) <= 60 else text[:57] + "..."


def _converted(kind: str, value: Any) -> tuple[bool, Any]:
    """Return (fits, value); numbers and booleans sent as text are accepted and converted."""
    if kind == "string":
        return isinstance(value, str), value
    if kind == "array":
        return isinstance(value, list), value
    if kind == "object":
        return isinstance(value, dict), value
    if kind == "boolean":
        if isinstance(value, bool):
            return True, value
        if isinstance(value, str) and value.strip().lower() in ("true", "false"):
            return True, value.strip().lower() == "true"
        return False, value
    if kind in ("integer", "number"):
        if isinstance(value, bool):
            return False, value
        if isinstance(value, str):
            try:
                value = float(value) if kind == "number" or not re.fullmatch(r"\s*[+-]?\d+\s*", value) else int(value)
            except ValueError:
                return False, value
        if not isinstance(value, (int, float)) or value != value or value in (float("inf"), float("-inf")):
            return False, value
        if kind == "integer" and isinstance(value, float):
            return (True, int(value)) if value.is_integer() else (False, value)
        return True, value
    return True, value


def _check_value(schema: dict[str, Any], value: Any, label: str) -> Any:
    kinds = [schema["type"]] if isinstance(schema.get("type"), str) else [
        option["type"] for option in schema.get("oneOf", []) if isinstance(option.get("type"), str)]
    if kinds:
        for kind in kinds:
            fits, converted = _converted(kind, value)
            if fits:
                value = converted
                break
        else:
            wanted = " or ".join(_KINDS.get(kind, kind) for kind in kinds)
            raise ArgumentError(f"'{label}' must be {wanted}, got {_shown(value)}.")
    allowed = schema.get("enum")
    if allowed and value not in allowed:
        same = [option for option in allowed if isinstance(value, str) and isinstance(option, str)
                and option.lower() == value.strip().lower()]
        if not same:
            near = difflib.get_close_matches(str(value), [str(option) for option in allowed], n=3)
            if len(allowed) > 25:
                hint = f" Close matches: {', '.join(near)}." if near else ""
                raise ArgumentError(f"'{label}' has no option {_shown(value)}; there are {len(allowed)} options.{hint}")
            raise ArgumentError(f"'{label}' must be one of: {', '.join(str(option) for option in allowed)}. "
                                f"Got {_shown(value)}.")
        value = same[0]
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        return [_check_value(schema["items"], item, f"{label}[{index}]") for index, item in enumerate(value)]
    if isinstance(value, dict) and isinstance(schema.get("properties"), dict):
        return check_arguments(schema, value, prefix=f"{label}.")
    return value


def check_arguments(schema: dict[str, Any], arguments: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    """Return the arguments ready for the tool, or raise ArgumentError naming the first problem.

    ``null`` means "not given". Limits such as minimum and maximum stay with the tools, because some
    of them adjust the value instead of refusing it.
    """
    properties = schema.get("properties", {})
    given = {name: value for name, value in arguments.items() if value is not None}
    unknown = [name for name in given if name not in properties]
    if unknown and schema.get("additionalProperties") is False:
        near = difflib.get_close_matches(unknown[0], list(properties), n=1)
        hint = f" Did you mean '{prefix}{near[0]}'?" if near else ""
        accepted = ", ".join(properties) or "none"
        raise ArgumentError(f"Unknown argument '{prefix}{unknown[0]}'.{hint} Accepted: {accepted}.")
    missing = [name for name in schema.get("required", []) if name not in given]
    if missing:
        listed = ", ".join(f"'{prefix}{name}'" for name in missing)
        raise ArgumentError(f"Missing required argument{'s' if len(missing) > 1 else ''}: {listed}.")
    return {name: _check_value(properties[name], value, prefix + name) if name in properties else value
            for name, value in given.items()}


# --------------------------------------------------------------------------- errors

_ERROR_NAME = re.compile(r"^(?:[A-Za-z_][\w.]*\.)?[A-Za-z_]*(?:Error|Exception|timeout|gaierror|herror|Expired): ?")
_ERRNO = re.compile(r"\[(?:Errno|WinError) [^\]]*\] ?")
_CAUSES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("connection refused", "actively refused", "unable to connect to port"),
     "Connection refused: nothing is listening there. Check that the server is running and that host and port are right."),
    (("timed out", "timeouterror"),
     "No answer before the timeout. Check host, port and firewall, or allow more time."),
    (("name or service not known", "nodename nor servname", "getaddrinfo failed", "no address associated",
      "temporary failure in name resolution"),
     "The host name could not be found. Check the spelling and your DNS."),
    (("network is unreachable", "no route to host", "unreachable network", "unreachable host"),
     "The host cannot be reached from this network."),
    (("connection reset", "forcibly closed", "broken pipe"),
     "The other side closed the connection. Check that the port belongs to the expected service."),
    (("certificate verify failed", "certificate has expired"),
     "The server's TLS certificate is not valid."),
)


def describe_failure_text(text: str) -> str:
    """Turn text such as ``ConnectionRefusedError: [Errno 111] ...`` into a sentence; keep other text."""
    if not (_ERROR_NAME.match(text) or _ERRNO.search(text) or "<urlopen error" in text):
        return text
    lowered = text.lower()
    for needles, sentence in _CAUSES:
        if any(needle in lowered for needle in needles):
            return sentence
    plain = re.sub(r"<urlopen error (.*)>", r"\1", _ERROR_NAME.sub("", text, count=1))
    plain = _ERRNO.sub("", plain).strip()
    return plain or text


def missing_package_message(error: ModuleNotFoundError) -> str:
    module = (error.name or "").split(".")[0]
    package = PIP_PACKAGES.get(module, module)
    return f"This tool needs the Python package '{package}'. Install it with: pip install {package}"


def describe_exception(error: BaseException) -> str:
    """Return the message a person should read for an exception raised by a tool."""
    if isinstance(error, ModuleNotFoundError):
        return missing_package_message(error)
    if isinstance(error, json.JSONDecodeError):
        return f"The input is not valid JSON: {error.msg} at line {error.lineno}, column {error.colno}."
    if isinstance(error, UnicodeDecodeError):
        return "The file is not UTF-8 text."
    if isinstance(error, OSError):
        name = f": {error.filename}" if error.filename else "."
        reasons = (
            (FileNotFoundError, "File or folder not found"),
            (PermissionError, "No permission to use this file or folder"),
            (IsADirectoryError, "Expected a file but this is a folder"),
            (NotADirectoryError, "Expected a folder but this is a file"),
            (FileExistsError, "This file or folder already exists"),
        )
        for kind, reason in reasons:
            if isinstance(error, kind):
                # Engines raise these with their own sentence; system errors carry an errno instead.
                return str(error) if error.errno is None and str(error) else reason + name
        return describe_failure_text(f"{type(error).__name__}: {error}")
    if isinstance(error, subprocess.TimeoutExpired):
        program = error.cmd[0] if isinstance(error.cmd, (list, tuple)) and error.cmd else error.cmd
        return f"The program '{Path(str(program)).name}' did not finish within {error.timeout:.0f} seconds."
    if type(error).__name__ in ("BadZipFile", "BadGzipFile"):
        return f"The archive is damaged or not in the expected format: {error}"
    if type(error).__name__ == "UnidentifiedImageError":
        return "The image file is damaged or has an unsupported format."
    if isinstance(error, (ValueError, RuntimeError)) and str(error) and not isinstance(error, RecursionError):
        return describe_failure_text(str(error))
    frame = traceback.extract_tb(error.__traceback__)[-1:] or None
    place = f" at {Path(frame[0].filename).name}:{frame[0].lineno}" if frame else ""
    return (f"{INTERNAL_ERROR_PREFIX} ({type(error).__name__}: {error}{place}). "
            "This is a bug in MinecraftKit; please report it with the arguments you used.")


# --------------------------------------------------------------------------- results

_FAILURE_KEYS = ("error", "disconnect_reason")


def _clean_failures(value: Any) -> None:
    if isinstance(value, dict):
        for key, inner in value.items():
            if key in _FAILURE_KEYS and isinstance(inner, str):
                value[key] = describe_failure_text(inner)
            else:
                _clean_failures(inner)
    elif isinstance(value, list):
        for inner in value:
            _clean_failures(inner)


def is_failure(payload: Any) -> bool:
    """True when a result says that the tool could not do its work (a bad grade is not a failure)."""
    return (
        isinstance(payload, dict)
        and (payload.get("ok") is False or payload.get("reachable") is False)
        and any(isinstance(payload.get(key), str) and payload[key].strip() for key in _FAILURE_KEYS)
    )


def _size(value: Any) -> int:
    return len(json.dumps(value, indent=2, ensure_ascii=False).encode("utf-8"))


def _largest(value: Any, path: str = "") -> tuple[int, Any, Any, str]:
    """Find the list or long text that takes the most room: (bytes, container, key, path)."""
    best: tuple[int, Any, Any, str] = (0, None, None, "")
    entries = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()
    for key, inner in entries:
        where = f"{path}.{key}" if path else str(key)
        if isinstance(inner, str) and len(inner) > 2_000 or isinstance(inner, list) and len(inner) > 5:
            size = _size(inner)
            if size > best[0]:
                best = (size, value, key, where)
        if isinstance(inner, (dict, list)):
            found = _largest(inner, where)
            # Prefer the inner container only when it holds most of the outer one.
            if found[0] > best[0] * 0.8:
                best = found
    return best


def shorten(payload: dict[str, Any], limit: int = MAX_TEXT_BYTES) -> dict[str, Any]:
    """Shorten the longest lists and texts until the result fits; say in ``shortened`` what was left out."""
    target = limit - 2_000
    notes: dict[str, str] = {}
    originals: dict[str, int] = {}
    size = _size(payload)
    for _round in range(200):
        if size <= target:
            break
        largest, container, key, where = _largest(payload)
        if container is None:
            break
        inner = container[key]
        if isinstance(inner, str):
            container[key] = f"[left out: {len(inner)} characters]"
            notes[where] = f"text of {len(inner)} characters left out"
        else:
            originals.setdefault(where, len(inner))
            # At most half per round, so that two big parts are shortened evenly.
            keep_share = max(0.5, 1 - (size - target) / largest)
            keep = max(5, min(len(inner) - 1, int(len(inner) * keep_share)))
            container[key] = inner[:keep]
            notes[where] = f"first {keep} of {originals[where]} entries"
        size = _size(payload)
    if notes:
        payload["shortened"] = {
            "reason": "The full result is too long. Use the tool's filters, a smaller limit or an output file.",
            **notes,
        }
    return payload


def finish_text(text: str, is_error: bool, limit: int = MAX_TEXT_BYTES) -> tuple[str, bool]:
    """Apply the result rules to the JSON text a tool returned."""
    too_long = len(text.encode("utf-8")) > limit
    if not too_long and not any(f'"{key}"' in text for key in _FAILURE_KEYS):
        return text, is_error
    try:
        payload = json.loads(text)
    except ValueError:
        return text, is_error
    if not isinstance(payload, dict):
        return text, is_error
    before = json.dumps(payload, sort_keys=True)
    _clean_failures(payload)
    if too_long:
        shorten(payload, limit)
    if json.dumps(payload, sort_keys=True) != before:
        text = json.dumps(payload, indent=2, ensure_ascii=False)
    return text, is_error or is_failure(payload)
