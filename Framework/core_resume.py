"""Verified, stage-boundary recovery for the local Core training command.

This module deliberately does not checkpoint optimizer state. A stage is reused
only after its complete output tree matches a receipt written after success.
Uncheckpointed, corrupt, or incomplete outputs are preserved in an archive and
that stage is rerun from its beginning.
"""
from datetime import datetime, timezone
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import shutil
import uuid

from experiment_identity import atomic_text
from threshold_audit import file_sha256


STATE_NAME = "core-run.json"
STATE_VERSION = 1
INCOMPLETE_MARKER = "TRAINING_STARTED"


@contextmanager
def output_lock(root):
    """Prevent concurrent train/resume writers for one output directory."""
    root = Path(root).resolve()
    lock = root.parent / f".{root.name}.core-train.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("a+b") as handle:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError(f"Core output already has an active train/resume process: {root}") from exc
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def inventory(root, roots):
    """Return exact SHA-256 inventory for stage roots, rejecting symlinks."""
    result = {}
    for item in roots:
        path = root / item
        if not path.exists() and not path.is_symlink():
            continue
        if path.is_symlink():
            raise ValueError(f"Refusing symlink in Core stage output: {item}")
        if path.is_file():
            candidates = [path]
        elif path.is_dir():
            candidates = sorted(path.rglob("*"))
            if any(p.is_symlink() for p in candidates):
                raise ValueError(f"Refusing symlink in Core stage output: {item}")
            candidates = [p for p in candidates if p.is_file()]
        else:
            raise ValueError(f"Unsupported Core stage output: {item}")
        for candidate in candidates:
            if candidate.stat().st_nlink != 1:
                raise ValueError(f"Refusing hard-linked Core stage artifact: {candidate}")
            relative = candidate.relative_to(root).as_posix()
            if relative in result:
                raise ValueError(f"Overlapping Core stage roots: {relative}")
            result[relative] = file_sha256(candidate)
    return dict(sorted(result.items()))


def start(root, identity, *, resume):
    """Create a new run receipt or load a matching incomplete run."""
    root = root.resolve()
    marker = root / INCOMPLETE_MARKER
    state_path = root / STATE_NAME
    bundle = root / "bundle.json"
    if not resume:
        root.mkdir(parents=True, exist_ok=True)
        if any(root.iterdir()):
            raise ValueError("Output directory must be empty; use --resume only for a matching incomplete Core run")
        with marker.open("x", encoding="utf-8") as f:
            f.write("Incomplete Core run; only receipt-verified completed stages may be reused.\n")
        state = {"schema_version": STATE_VERSION, "identity": identity, "stages": {}}
        save(root, state)
        return state

    if bundle.exists():
        raise ValueError("Core bundle already completed; refusing to resume or overwrite it")
    if not marker.is_file() or not state_path.is_file():
        raise ValueError("--resume requires an incomplete Core run with TRAINING_STARTED and core-run.json")
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("Core resume receipt is missing or invalid; preserve this output and start in a new directory") from exc
    if state.get("schema_version") != STATE_VERSION or state.get("identity") != identity:
        raise ValueError("Core resume identity mismatch (source, config, code, or runtime changed)")
    if not isinstance(state.get("stages"), dict):
        raise ValueError("Core resume stage inventory is invalid; preserve this output and start in a new directory")
    return state


def save(root, state):
    atomic_text(root / STATE_NAME, json.dumps(state, indent=2, allow_nan=False) + "\n", root)


def _archive(root, stage, roots):
    existing = [item for item in roots if (root / item).exists() or (root / item).is_symlink()]
    if not existing:
        return
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    archive = root / ".recovery" / f"{stage}-{stamp}-{uuid.uuid4().hex[:8]}"
    archive.mkdir(parents=True, exist_ok=False)
    for item in existing:
        source = root / item
        target = archive / item
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(source, target)
    print(f"Preserved stale {stage} outputs at {archive}", flush=True)


def run_stage(root, state, stage, roots, action, *, validator=None):
    """Reuse a matching completed stage, otherwise archive and rerun it.

    Returns ``(result, reused)``. ``validator`` performs protocol-specific
    receipt validation after the byte inventory matches (for example E2).
    """
    roots = [Path(item).as_posix() for item in roots]
    previous = state["stages"].get(stage)
    if isinstance(previous, dict) and previous.get("roots") == roots:
        try:
            current = inventory(root, roots)
            valid = bool(current) and current == previous.get("files")
            if valid and validator is not None:
                valid = bool(validator())
            if valid:
                print(f"Reusing verified Core stage: {stage}", flush=True)
                return None, True
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            pass

    _archive(root, stage, roots)
    state["stages"].pop(stage, None)
    save(root, state)
    result = action()
    files = inventory(root, roots)
    if not files:
        raise ValueError(f"Core stage {stage} produced no verifiable artifacts")
    record = {"roots": roots, "files": files}
    if validator is not None and not validator():
        raise ValueError(f"Core stage {stage} failed its protocol receipt check")
    state["stages"][stage] = record
    save(root, state)
    return result, False
