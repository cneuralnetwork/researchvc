"""Content-addressed object store.

Layout: ``.rvc/objects/<id[:2]>/<id[2:]>``. Each file begins with a one-byte codec marker:
``Z`` (zlib-compressed) or ``R`` (raw). The *id* is always the SHA-256 of the uncompressed
object bytes; the codec is a storage detail and never affects identity.

Writes stream into ``objects/tmp`` and are published with an atomic ``os.replace``; a crash
leaves at most an orphan temp file (removed by ``gc``), never a partially written object.
"""

from __future__ import annotations

import hashlib
import io
import os
import tempfile
import zlib
from collections.abc import Iterator
from pathlib import Path
from typing import BinaryIO

from .canonical import envelope, is_hash, parse_envelope, sha256_hex
from .errors import CorruptObject, ObjectNotFound, ValidationError

CHUNK = 1024 * 1024
DEFAULT_COMPRESS_LIMIT = 64 * 1024 * 1024  # larger blobs are stored raw (usually incompressible)


def _fsync_dir(path: Path) -> None:
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


class ObjectStore:
    def __init__(self, root: Path, compress_limit: int = DEFAULT_COMPRESS_LIMIT, fsync: bool = True):
        self.root = Path(root)
        self.tmp = self.root / "tmp"
        self.compress_limit = compress_limit
        self.fsync = fsync

    # ------------------------------------------------------------------ paths
    def path_for(self, oid: str) -> Path:
        if not is_hash(oid):
            raise ValidationError(f"invalid object id {oid!r}")
        return self.root / oid[:2] / oid[2:]

    def has(self, oid: str) -> bool:
        return is_hash(oid) and self.path_for(oid).exists()

    # ------------------------------------------------------------------ writes
    def _publish(self, tmp_path: Path, oid: str) -> None:
        final = self.path_for(oid)
        if final.exists():
            os.unlink(tmp_path)  # dedup: identical content already stored
            return
        final.parent.mkdir(parents=True, exist_ok=True)
        os.replace(tmp_path, final)
        if self.fsync:
            _fsync_dir(final.parent)

    def _tmpfile(self) -> tuple[BinaryIO, Path]:
        self.tmp.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(dir=self.tmp, prefix="obj-")
        return os.fdopen(fd, "wb"), Path(name)

    def put_bytes(self, data: bytes) -> str:
        oid = sha256_hex(data)
        if self.has(oid):
            return oid
        f, tmp = self._tmpfile()
        try:
            with f:
                if len(data) <= self.compress_limit:
                    f.write(b"Z" + zlib.compress(data, 6))
                else:
                    f.write(b"R" + data)
                f.flush()
                if self.fsync:
                    os.fsync(f.fileno())
            self._publish(tmp, oid)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        return oid

    def put_stream(self, src: BinaryIO, size_hint: int | None = None) -> tuple[str, int]:
        """Stream ``src`` into the store without loading it in memory. Returns (id, size)."""
        first = src.read(CHUNK)
        compress = size_hint is not None and size_hint <= self.compress_limit and _compressible(first)
        h = hashlib.sha256()
        size = 0
        f, tmp = self._tmpfile()
        try:
            with f:
                if compress:
                    f.write(b"Z")
                    comp = zlib.compressobj(6 if (size_hint or 0) < 8 * CHUNK else 1)
                    chunk = first
                    while chunk:
                        h.update(chunk)
                        size += len(chunk)
                        f.write(comp.compress(chunk))
                        chunk = src.read(CHUNK)
                    f.write(comp.flush())
                else:
                    f.write(b"R")
                    chunk = first
                    while chunk:
                        h.update(chunk)
                        size += len(chunk)
                        f.write(chunk)
                        chunk = src.read(CHUNK)
                f.flush()
                if self.fsync:
                    os.fsync(f.fileno())
            oid = h.hexdigest()
            self._publish(tmp, oid)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        return oid, size

    def put_file(self, path: Path) -> tuple[str, int]:
        size = path.stat().st_size
        with open(path, "rb") as fh:
            return self.put_stream(fh, size_hint=size)

    def put_object(self, obj_type: str, payload: dict, schema_version: int = 1) -> str:
        return self.put_bytes(envelope(obj_type, schema_version, payload))

    # ------------------------------------------------------------------ reads
    def open(self, oid: str) -> BinaryIO:
        """Return a binary stream of the *decoded* object bytes (not verified)."""
        p = self.path_for(oid)
        try:
            fh = open(p, "rb")
        except FileNotFoundError:
            raise ObjectNotFound(f"object {oid} not found") from None
        marker = fh.read(1)
        if marker == b"R":
            return fh
        if marker == b"Z":
            return _ZlibReader(fh)  # type: ignore[return-value]
        fh.close()
        raise CorruptObject(f"object {oid} has unknown codec marker {marker!r}")

    def iter_chunks(self, oid: str, verify: bool = True) -> Iterator[bytes]:
        h = hashlib.sha256()
        with self.open(oid) as fh:
            while chunk := fh.read(CHUNK):
                if verify:
                    h.update(chunk)
                yield chunk
        if verify and h.hexdigest() != oid:
            raise CorruptObject(f"object {oid} failed integrity check")

    def get_bytes(self, oid: str, verify: bool = True) -> bytes:
        with self.open(oid) as fh:
            try:
                data = fh.read()
            except zlib.error as e:
                raise CorruptObject(f"object {oid} cannot be decompressed: {e}") from e
        if verify and sha256_hex(data) != oid:
            raise CorruptObject(f"object {oid} failed integrity check")
        return data

    def get_object(self, oid: str, expected_type: str | None = None) -> tuple[str, int, dict]:
        data = self.get_bytes(oid)
        try:
            t, v, payload = parse_envelope(data)
        except ValueError as e:
            raise CorruptObject(f"object {oid}: {e}") from e
        if expected_type and t != expected_type:
            raise ValidationError(f"object {oid} is a {t}, expected {expected_type}")
        return t, v, payload

    def size(self, oid: str) -> int:
        n = 0
        for chunk in self.iter_chunks(oid, verify=False):
            n += len(chunk)
        return n

    def verify(self, oid: str) -> bool:
        try:
            for _ in self.iter_chunks(oid, verify=True):
                pass
            return True
        except (CorruptObject, zlib.error, ObjectNotFound):
            return False

    def checkout_to(self, oid: str, dest: Path) -> None:
        """Materialize a blob at ``dest`` atomically, verifying its hash while streaming."""
        dest.parent.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(dir=dest.parent, prefix=".rvc-tmp-")
        try:
            with os.fdopen(fd, "wb") as out:
                for chunk in self.iter_chunks(oid, verify=True):
                    out.write(chunk)
            os.replace(name, dest)
        except BaseException:
            Path(name).unlink(missing_ok=True)
            raise

    def all_ids(self) -> Iterator[str]:
        if not self.root.exists():
            return
        for d in sorted(self.root.iterdir()):
            if len(d.name) != 2 or not d.is_dir():
                continue
            for f in sorted(d.iterdir()):
                oid = d.name + f.name
                if is_hash(oid):
                    yield oid

    def delete(self, oid: str) -> None:
        self.path_for(oid).unlink(missing_ok=True)


def _compressible(sample: bytes) -> bool:
    """Store already-compressed data (checkpoints, parquet, images) raw: compression wastes CPU."""
    if len(sample) < 4096:
        return True
    probe = sample[:65536]
    return len(zlib.compress(probe, 1)) < 0.9 * len(probe)


class _ZlibReader(io.RawIOBase):
    def __init__(self, fh: BinaryIO):
        self._fh = fh
        self._d = zlib.decompressobj()
        self._buf = b""
        self._eof = False

    def readable(self) -> bool:
        return True

    def readinto(self, b) -> int:  # type: ignore[override]
        while not self._buf and not self._eof:
            raw = self._fh.read(CHUNK)
            if not raw:
                self._buf += self._d.flush()
                self._eof = True
                break
            self._buf += self._d.decompress(raw)
        n = min(len(b), len(self._buf))
        b[:n] = self._buf[:n]
        self._buf = self._buf[n:]
        return n

    def read(self, size: int = -1) -> bytes:
        if size is None or size < 0:
            parts = []
            while chunk := self.read(CHUNK):
                parts.append(chunk)
            return b"".join(parts)
        buf = bytearray(size)
        n = self.readinto(buf)
        return bytes(buf[:n])

    def close(self) -> None:
        self._fh.close()
        super().close()
