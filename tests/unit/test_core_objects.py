import hashlib
import io
import zlib

import pytest

from rvc_core.canonical import CanonicalizationError, canonical_bytes, envelope, parse_envelope
from rvc_core.errors import CorruptObject, ValidationError
from rvc_core.objects import Commit, ManifestEntry, manifest_payload, normalize_repo_path, parse_manifest
from rvc_core.store import ObjectStore


def test_canonical_is_key_order_independent():
    a = canonical_bytes({"b": 1, "a": [1, 2, {"z": 1.5, "y": None}]})
    b = canonical_bytes({"a": [1, 2, {"y": None, "z": 1.5}], "b": 1})
    assert a == b == b'{"a":[1,2,{"y":null,"z":1.5}],"b":1}'


def test_canonical_unicode_nfc_and_negative_zero():
    # "é" composed vs decomposed must serialize identically
    assert canonical_bytes({"k": "e\u0301"}) == canonical_bytes({"k": "\u00e9"})
    assert canonical_bytes(-0.0) == canonical_bytes(0.0)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), {1: "x"}, {"s": {1, 2}}])
def test_canonical_rejects(bad):
    with pytest.raises(CanonicalizationError):
        canonical_bytes(bad)


def test_parse_envelope_rejects_noncanonical():
    good = envelope("graph", 1, {"nodes": {}, "edges": {}})
    assert parse_envelope(good)[0] == "graph"
    with pytest.raises(CanonicalizationError):
        parse_envelope(b'{"type":"graph","schema_version":1,"payload":{"nodes":{},"edges":{}}}')


def test_store_roundtrip_dedup_and_blob_id_is_sha256(tmp_path):
    s = ObjectStore(tmp_path / "o", fsync=False)
    data = b"hello research\n"
    oid = s.put_bytes(data)
    assert oid == hashlib.sha256(data).hexdigest()
    assert s.put_bytes(data) == oid  # dedup
    assert len(list(s.all_ids())) == 1
    assert s.get_bytes(oid) == data


def test_store_streaming_large_raw(tmp_path):
    s = ObjectStore(tmp_path / "o", compress_limit=10, fsync=False)
    payload = b"x" * (3 * 1024 * 1024 + 7)
    oid, size = s.put_stream(io.BytesIO(payload), size_hint=len(payload))
    assert size == len(payload)
    assert s.path_for(oid).read_bytes()[:1] == b"R"
    assert b"".join(s.iter_chunks(oid)) == payload


def test_store_detects_corruption(tmp_path):
    s = ObjectStore(tmp_path / "o", fsync=False)
    oid = s.put_bytes(b"important result 0.782")
    p = s.path_for(oid)
    p.write_bytes(b"Z" + zlib.compress(b"important result 0.999"))
    assert not s.verify(oid)
    with pytest.raises(CorruptObject):
        s.get_bytes(oid)


def test_interrupted_write_leaves_no_object(tmp_path, monkeypatch):
    s = ObjectStore(tmp_path / "o", fsync=False)

    class Boom(io.BytesIO):
        def read(self, n=-1):
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        s.put_stream(Boom(b"abc"), size_hint=3)
    assert list(s.all_ids()) == []
    assert not s.tmp.exists() or list(s.tmp.iterdir()) == []


@pytest.mark.parametrize("bad", ["../x", "/etc/passwd", "a/../../b", ".rvc/HEAD", "C:/x", "a\\b", ""])
def test_path_normalization_rejects_traversal(bad):
    with pytest.raises(ValidationError):
        normalize_repo_path(bad)


def test_manifest_requires_sorted_unique():
    e1 = ManifestEntry("b.txt", "file", "a" * 64, 1)
    e2 = ManifestEntry("a.txt", "file", "b" * 64, 1)
    p = manifest_payload([e1, e2])
    assert [e["path"] for e in p["entries"]] == ["a.txt", "b.txt"]
    p["entries"].reverse()
    with pytest.raises(ValidationError):
        parse_manifest(p)


def test_identical_commits_hash_identically(tmp_path):
    s = ObjectStore(tmp_path / "o", fsync=False)
    c = Commit([], "a" * 64, "b" * 64, {"name": "R", "email": "r@x"}, "2026-01-01T00:00:00Z", "m\n",
               artifact_versions=["c" * 64, "c" * 64])
    p1 = c.to_payload()
    p2 = Commit([], "a" * 64, "b" * 64, {"email": "r@x", "name": "R"}, "2026-01-01T00:00:00Z", "m\n",
                artifact_versions=["c" * 64]).to_payload()
    assert s.put_object("commit", p1) == s.put_object("commit", p2)
