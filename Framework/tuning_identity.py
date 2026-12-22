"""Bind a tuning run to its data, code, search grid and runtime, so results cannot be resumed or reused elsewhere."""
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import platform

from threshold_audit import file_sha256

# The test split is not listed because tuning must not open it.
DATA_FILES = ("meta.json", "X_train.pkl", "Y_train.pkl", "X_val.pkl", "Y_val.pkl")
CODE_FILES = ("tuning_identity.py", "stage2.py", "All_models.py", "prep_utils.py", "tabnet_model.py")
PACKAGES = ("numpy", "pandas", "scikit-learn", "imbalanced-learn", "torch", "pytorch-tabnet")


def package_versions():
    found = {}
    for name in PACKAGES:
        try:
            found[name] = version(name)
        except PackageNotFoundError:
            found[name] = None
    return found


def accelerator(device):
    if device != "cuda":
        return "cpu"
    import torch
    return torch.cuda.get_device_name(0)


def tuning_identity(script, data_dir, seed, device, grid, fixed=None):
    code = Path(__file__).resolve().parent
    return {
        "seed": seed, "grid": grid, "fixed_settings": fixed or {},
        "data_sha256": {name: file_sha256(Path(data_dir) / name) for name in DATA_FILES},
        "code_sha256": {name: file_sha256(code / name) for name in (Path(script).name, *CODE_FILES)},
        "runtime": {"python": platform.python_version(), "machine": platform.machine(),
                    "device": device, "accelerator": accelerator(device), "packages": package_versions()},
    }


def refuse_changed(previous, current):
    """Raise when stored trials do not belong to exactly this experiment."""
    if not isinstance(previous, dict):
        raise SystemExit("trials.json has no identity record; refusing to resume, use a new output directory")
    changed = sorted(key for key in current if previous.get(key) != current[key])
    if changed or set(previous) != set(current):
        raise SystemExit(f"trials.json belongs to another experiment ({', '.join(changed) or 'fields'} differ); "
                         "refusing to resume")
