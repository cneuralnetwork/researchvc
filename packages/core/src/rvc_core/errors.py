"""Structured error hierarchy. Each error maps to a stable CLI exit code and API code."""

from __future__ import annotations


class RvcError(Exception):
    code = "rvc_error"
    exit_code = 1

    def __init__(self, message: str, *, hint: str | None = None, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.hint = hint
        self.details = details or {}

    def to_dict(self) -> dict:
        d: dict = {"error": self.code, "message": self.message}
        if self.hint:
            d["hint"] = self.hint
        if self.details:
            d["details"] = self.details
        return d


class NotARepository(RvcError):
    code = "not_a_repository"
    exit_code = 2


class ObjectNotFound(RvcError):
    code = "object_not_found"
    exit_code = 3


class CorruptObject(RvcError):
    code = "corrupt_object"
    exit_code = 4


class InvalidRevision(RvcError):
    code = "invalid_revision"
    exit_code = 5


class RefConflict(RvcError):
    """Compare-and-swap on a reference failed (someone else moved it)."""

    code = "ref_conflict"
    exit_code = 6


class LockError(RvcError):
    code = "locked"
    exit_code = 7


class DirtyWorkingTree(RvcError):
    code = "dirty_working_tree"
    exit_code = 8


class MergeConflict(RvcError):
    code = "merge_conflict"
    exit_code = 9


class ValidationError(RvcError):
    code = "validation_error"
    exit_code = 10


class NothingToCommit(RvcError):
    code = "nothing_to_commit"
    exit_code = 11


class RemoteError(RvcError):
    code = "remote_error"
    exit_code = 12


class ImmutableError(RvcError):
    code = "immutable"
    exit_code = 13


class PolicyError(RvcError):
    """An operation is blocked by a privacy/safety policy (e.g. external AI disabled)."""

    code = "policy_blocked"
    exit_code = 14
