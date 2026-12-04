"""Canonical serialization and object identity.

Every structured object is serialized as a *canonical JSON envelope*::

    {"payload": {...}, "schema_version": N, "type": "<object type>"}

Canonical form rules (see docs/protocol/object-model.md):

* UTF-8, keys sorted by Unicode code point, separators ``,`` and ``:`` (no whitespace)
* non-ASCII characters emitted literally (``ensure_ascii=False``), strings NFC-normalized
* integers in plain decimal; floats in Python's shortest round-trip ``repr``; ``-0.0`` → ``0.0``
* NaN / ±Infinity are rejected (encode them as strings if needed)
* ``None`` values *are* kept (``null``) — callers drop optional keys explicitly
* only dict / list / str / int / float / bool / None are allowed; tuples become lists

The object id is ``sha256(canonical_bytes)`` in lowercase hex.
"""

from __future__ import annotations

import hashlib
import json
import math
import unicodedata
from typing import Any

HASH_HEX_LEN = 64


class CanonicalizationError(ValueError):
    pass


def _normalize(value: Any, path: str = "$") -> Any:
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise CanonicalizationError(f"non-finite float at {path}")
        if value == 0.0:
            return 0.0
        return value
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value)
    if isinstance(value, (list, tuple)):
        return [_normalize(v, f"{path}[{i}]") for i, v in enumerate(value)]
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in value.items():
            if not isinstance(k, str):
                raise CanonicalizationError(f"non-string key {k!r} at {path}")
            nk = unicodedata.normalize("NFC", k)
            if nk in out:
                raise CanonicalizationError(f"duplicate key after normalization {nk!r} at {path}")
            out[nk] = _normalize(v, f"{path}.{nk}")
        return out
    raise CanonicalizationError(f"unsupported type {type(value).__name__} at {path}")


def canonical_bytes(value: Any) -> bytes:
    norm = _normalize(value)
    return json.dumps(
        norm, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def envelope(obj_type: str, schema_version: int, payload: dict[str, Any]) -> bytes:
    return canonical_bytes({"type": obj_type, "schema_version": schema_version, "payload": payload})


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_hash(s: str) -> bool:
    return len(s) == HASH_HEX_LEN and all(c in "0123456789abcdef" for c in s)


def parse_envelope(data: bytes) -> tuple[str, int, dict[str, Any]]:
    """Parse and *verify canonicality* of an envelope.

    Rejecting non-canonical bytes guarantees one logical object ↔ one id.
    """
    try:
        obj = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise CanonicalizationError(f"not a structured object: {e}") from e
    if not isinstance(obj, dict) or set(obj) != {"type", "schema_version", "payload"}:
        raise CanonicalizationError("envelope must have exactly type, schema_version, payload")
    if canonical_bytes(obj) != data:
        raise CanonicalizationError("object bytes are not in canonical form")
    if not isinstance(obj["type"], str) or not isinstance(obj["schema_version"], int):
        raise CanonicalizationError("invalid envelope header")
    if not isinstance(obj["payload"], dict):
        raise CanonicalizationError("payload must be an object")
    return obj["type"], obj["schema_version"], obj["payload"]
