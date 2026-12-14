"""Durable JSON job receipts for detached Core XAI jobs."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile


SCHEMA_VERSION = 1
TERMINAL_STATES = {"completed", "failed", "cancelled", "interrupted"}


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def atomic_write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     prefix=f".{path.name}.", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(value, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def create_job(path, **fields):
    path = Path(path)
    if path.exists() or path.is_symlink():
        raise ValueError(f"XAI job status path already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    receipt = {
        "schema_version": SCHEMA_VERSION,
        "state": "running",
        "phase": "detecting",
        "created_at": utc_now(),
        "updated_at": utc_now(),
        **fields,
    }
    # Lock separately; readers never observe an empty placeholder receipt.
    lock = path.with_name(f".{path.name}.lock")
    descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(descriptor)
    try:
        if path.exists() or path.is_symlink():
            raise ValueError(f"XAI job status path already exists: {path}")
        atomic_write_json(path, receipt)
    finally:
        lock.unlink(missing_ok=True)
    return receipt


def read_job(path):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("Refusing symlinked XAI job status")
    data = json.loads(path.read_text(encoding="utf-8"))
    if type(data.get("schema_version")) is not int or data["schema_version"] != SCHEMA_VERSION:
        raise ValueError("Unsupported XAI job status schema")
    if data.get("state") not in {"running", *TERMINAL_STATES}:
        raise ValueError("Invalid XAI job state")
    return data


def update_job(path, *, state=None, phase=None, **fields):
    receipt = read_job(path)
    if receipt["state"] in TERMINAL_STATES and state != receipt["state"]:
        raise ValueError(f"Cannot update terminal XAI job state: {receipt['state']}")
    if state is not None:
        receipt["state"] = state
    if phase is not None:
        receipt["phase"] = phase
    receipt.update(fields)
    receipt["updated_at"] = utc_now()
    atomic_write_json(path, receipt)
    return receipt


def mark_interrupted(path, reason):
    receipt = read_job(path)
    if receipt["state"] in TERMINAL_STATES:
        return receipt
    return update_job(path, state="interrupted", phase="interrupted", error=reason,
                      finished_at=utc_now())
