"""TabNet attack-type classifier (Stage 2) with a scikit-learn style interface.

PyTorch and pytorch-tabnet are imported only when a model is built or loaded, so importing this module
never loads PyTorch. LightGBM and PyTorch must not be trained in the same process on macOS: their
separate OpenMP runtimes can deadlock.
"""

import copy
import hashlib
import json
import os
import pickle
import random
import tempfile
import warnings
from importlib.metadata import version

import numpy as np
import pandas as pd


def _array_sha256(value):
    array = np.ascontiguousarray(value)
    digest = hashlib.sha256()
    digest.update(array.dtype.str.encode("ascii"))
    digest.update(json.dumps(array.shape).encode("ascii"))
    digest.update(memoryview(array).cast("B"))
    return digest.hexdigest()


def _rng_checkpoint(torch, device):
    numpy_state = np.random.get_state()
    state = {
        "python": _lists(random.getstate()),
        "numpy": [numpy_state[0], numpy_state[1].tolist(), int(numpy_state[2]),
                  int(numpy_state[3]), float(numpy_state[4])],
        "torch_cpu": torch.get_rng_state().cpu(),
        "torch_cuda": [],
    }
    if str(device).startswith("cuda") and torch.cuda.is_available():
        state["torch_cuda"] = [value.cpu() for value in torch.cuda.get_rng_state_all()]
    return state


def _lists(value):
    return [_lists(item) for item in value] if isinstance(value, tuple) else value


def _tuples(value):
    return tuple(_tuples(item) for item in value) if isinstance(value, list) else value


def _restore_rng(torch, state, device):
    random.setstate(_tuples(state["python"]))
    numpy_state = state["numpy"]
    np.random.set_state((numpy_state[0], np.asarray(numpy_state[1], dtype=np.uint32),
                         int(numpy_state[2]), int(numpy_state[3]), float(numpy_state[4])))
    torch.set_rng_state(state["torch_cpu"].cpu())
    if state.get("torch_cuda") and str(device).startswith("cuda") and torch.cuda.is_available():
        torch.cuda.set_rng_state_all([value.cpu() for value in state["torch_cuda"]])


def _sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _checkpoint_identity(seed, device, params, x_train, y_train, x_val, y_val, feature_names):
    import torch

    return {
        "schema_version": 1,
        "seed": int(seed),
        "device": str(device),
        "params": params,
        "feature_names": feature_names,
        "inputs_sha256": {
            "X_train": _array_sha256(x_train), "y_train": _array_sha256(y_train),
            "X_val": _array_sha256(x_val), "y_val": _array_sha256(y_val),
        },
        "runtime": {
            "python": __import__("sys").version.split()[0],
            "platform": __import__("sys").platform,
            "machine": __import__("platform").machine(),
            "numpy": np.__version__, "torch": str(torch.__version__),
            "pytorch_tabnet": version("pytorch-tabnet"),
            "cuda": torch.version.cuda,
            "gpu": (torch.cuda.get_device_name(0)
                    if str(device).startswith("cuda") and torch.cuda.is_available() else None),
        },
        "tabnet_model_sha256": _sha256_file(__file__),
    }


def _archive_checkpoint(directory):
    directory = os.path.abspath(os.fspath(directory))
    if not os.path.isdir(directory) or os.path.islink(directory):
        return
    entries = list(os.scandir(directory))
    if not entries:
        return
    recovery = os.path.join(os.path.dirname(directory), ".recovery")
    os.makedirs(recovery, exist_ok=True)
    preserved = tempfile.mkdtemp(prefix="tabnet-checkpoint-", dir=recovery)
    for entry in entries:
        if entry.is_symlink():
            raise ValueError(f"Refusing symlink in TabNet checkpoint directory: {entry.path}")
        os.replace(entry.path, os.path.join(preserved, entry.name))
    print(f"Preserved invalid TabNet checkpoint at {preserved}; starting this model from scratch.", flush=True)


def _load_checkpoint(directory, identity, torch):
    receipt_path = os.path.join(directory, "checkpoint.json")
    if not os.path.exists(receipt_path):
        return None
    if os.path.islink(directory) or os.path.islink(receipt_path):
        raise ValueError("Refusing symlink in TabNet checkpoint path")
    try:
        with open(receipt_path, encoding="utf-8") as handle:
            receipt = json.load(handle)
        if receipt.get("identity") != identity:
            raise ValueError("TabNet checkpoint identity mismatch (data, seed, parameters, or runtime changed)")
        name = receipt.get("checkpoint_file")
        if (not isinstance(name, str) or os.path.basename(name) != name
                or not name.startswith("checkpoint-") or not name.endswith(".pt")):
            raise ValueError("Invalid TabNet checkpoint filename in receipt")
        checkpoint = os.path.join(directory, name)
        if os.path.islink(checkpoint):
            raise ValueError("Refusing symlink in TabNet checkpoint path")
        if not os.path.isfile(checkpoint) or receipt.get("checkpoint_sha256") != _sha256_file(checkpoint):
            raise ValueError("TabNet checkpoint checksum mismatch")
        payload = torch.load(checkpoint, map_location="cpu", weights_only=True)
        if payload.get("identity") != identity:
            raise ValueError("TabNet checkpoint payload identity mismatch")
        return payload
    except ValueError as exc:
        if "identity mismatch" in str(exc):
            raise
        _archive_checkpoint(directory)
        return None
    except (OSError, json.JSONDecodeError, RuntimeError, EOFError, KeyError,
            TypeError, AttributeError, pickle.UnpicklingError):
        _archive_checkpoint(directory)
        return None


def _save_checkpoint(directory, payload):
    import torch

    os.makedirs(directory, exist_ok=True)
    if os.path.islink(directory):
        raise ValueError("Refusing symlink TabNet checkpoint directory")
    receipt_path = os.path.join(directory, "checkpoint.json")
    fd, temporary = tempfile.mkstemp(prefix=".checkpoint-", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "wb") as handle:
            torch.save(payload, handle)
            handle.flush()
            os.fsync(handle.fileno())
        checkpoint_sha256 = _sha256_file(temporary)
        checkpoint_name = f"checkpoint-{checkpoint_sha256}.pt"
        checkpoint = os.path.join(directory, checkpoint_name)
        os.replace(temporary, checkpoint)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    receipt = {"identity": payload["identity"], "checkpoint_file": checkpoint_name,
               "checkpoint_sha256": checkpoint_sha256}
    fd, temporary = tempfile.mkstemp(prefix=".receipt-", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(receipt, handle, sort_keys=True, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, receipt_path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    directory_fd = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
    versions = []
    for entry in os.scandir(directory):
        if entry.name.startswith("checkpoint-") and entry.name.endswith(".pt"):
            if entry.is_symlink():
                raise ValueError(f"Refusing symlink in TabNet checkpoint directory: {entry.path}")
            versions.append((entry.stat().st_mtime_ns, entry.path, entry.name))
    previous = {checkpoint_name}
    older = sorted((entry for entry in versions if entry[2] != checkpoint_name), reverse=True)
    if older:
        previous.add(older[0][2])
    for _, path, name in versions:
        if name not in previous:
            os.unlink(path)

DEFAULT_PARAMS = {
    "n_d": 8,
    "n_a": 8,
    "n_steps": 3,
    "gamma": 1.3,
    "lambda_sparse": 1e-3,
    "learning_rate": 2e-2,
    "batch_size": 1024,
    "virtual_batch_size": 128,
    "max_epochs": 100,
    "patience": 10,
}


def _as_float32(X):
    return np.ascontiguousarray(X.to_numpy() if isinstance(X, pd.DataFrame) else np.asarray(X), dtype=np.float32)


def _zip_base(path):
    path = os.fspath(path)
    return path[:-4] if path.endswith(".zip") else path


class TabNetModel:
    """Wraps pytorch_tabnet.TabNetClassifier.

    Labels must be 0..k-1 and every label must occur in the training data, so that column j of
    `predict_proba` is class j. Early stopping uses the validation log-loss only; the weights of the best
    epoch are restored after training.
    """

    def __init__(self, seed=42, device="cpu", verbose=0, **params):
        unknown = set(params) - set(DEFAULT_PARAMS)
        if unknown:
            raise ValueError(f"Unknown TabNet parameters: {sorted(unknown)}")
        self.params = dict(DEFAULT_PARAMS, **params)
        self.seed = seed
        self.device = device
        self.verbose = verbose
        self.model = None
        self.feature_names_ = None
        self.n_classes_ = None
        self.training_info_ = {}

    def _build(self):
        import torch
        from pytorch_tabnet.tab_model import TabNetClassifier

        p = self.params
        return TabNetClassifier(
            n_d=p["n_d"],
            n_a=p["n_a"],
            n_steps=p["n_steps"],
            gamma=p["gamma"],
            lambda_sparse=p["lambda_sparse"],
            optimizer_fn=torch.optim.Adam,
            optimizer_params={"lr": p["learning_rate"]},
            seed=self.seed,
            device_name=self.device,
            verbose=self.verbose,
        )

    def fit(self, X_train, y_train, X_val, y_val):
        return self._fit(X_train, y_train, X_val, y_val, checkpoint_dir=None)

    def fit_resumable(self, X_train, y_train, X_val, y_val, checkpoint_dir):
        """Fit with identity-bound, atomic epoch checkpoints restoring optimizer and RNG state."""
        return self._fit(X_train, y_train, X_val, y_val, checkpoint_dir=checkpoint_dir)

    def _fit(self, X_train, y_train, X_val, y_val, checkpoint_dir):
        y_train = np.asarray(y_train).astype(np.int64)
        y_val = np.asarray(y_val).astype(np.int64)
        n_classes = int(y_train.max()) + 1 if len(y_train) else 0
        missing = sorted(set(range(n_classes)) - set(np.unique(y_train).tolist()))
        if n_classes < 2 or missing or y_train.min() < 0:
            raise ValueError(f"Training labels must cover 0..k-1 with k >= 2 (missing: {missing})")
        if len(y_val) and (y_val.min() < 0 or y_val.max() >= n_classes):
            raise ValueError("Validation labels must be within the training label range")
        self.feature_names_ = list(X_train.columns) if isinstance(X_train, pd.DataFrame) else None
        self.n_classes_ = n_classes

        if checkpoint_dir is not None:
            return self._fit_checkpointed(X_train, y_train, X_val, y_val, checkpoint_dir)

        self.model = self._build()
        p = self.params
        self.model.fit(
            _as_float32(X_train),
            y_train,
            eval_set=[(_as_float32(X_val), y_val)],
            eval_name=["val"],
            eval_metric=["logloss"],
            max_epochs=p["max_epochs"],
            patience=p["patience"],
            batch_size=p["batch_size"],
            virtual_batch_size=p["virtual_batch_size"],
        )
        if list(self.model.classes_) != list(range(n_classes)):
            raise RuntimeError(f"Unexpected class order from TabNet: {list(self.model.classes_)}")
        history = self.model.history
        self.training_info_ = {
            "best_epoch": int(self.model.best_epoch),
            "best_val_logloss": float(self.model.best_cost),
            "epochs_run": len(history["loss"]),
        }
        return self

    def _fit_checkpointed(self, X_train, y_train, X_val, y_val, checkpoint_dir):
        import torch
        from pytorch_tabnet.callbacks import Callback

        x_train = _as_float32(X_train)
        x_val = _as_float32(X_val)
        identity = _checkpoint_identity(
            self.seed, self.device, self.params, x_train, y_train, x_val, y_val,
            self.feature_names_,
        )
        checkpoint_dir = os.path.abspath(os.fspath(checkpoint_dir))
        if os.path.lexists(checkpoint_dir) and (
            not os.path.isdir(checkpoint_dir) or os.path.islink(checkpoint_dir)
        ):
            raise ValueError("TabNet checkpoint path must be a real directory")
        payload = _load_checkpoint(checkpoint_dir, identity, torch)

        if payload is None:
            state = {
                "identity": identity, "epochs_run": 0, "best_epoch": 0,
                "best_val_logloss": float("inf"), "wait": 0,
                "stop_requested": False, "completed": False,
                "best_state": None, "model_state": None,
                "optimizer_state": None, "rng_state": None, "history": [],
            }
            self.model = self._build()
            warm_start = False
        else:
            state = payload
            self.model = self._build()
            self.model.input_dim = x_train.shape[1]
            self.model.update_fit_params(x_train, y_train, [(x_val, y_val)], 0)
            # Set before network construction: GhostBatchNorm layers keep their own size.
            self.model.virtual_batch_size = self.params["virtual_batch_size"]
            self.model._set_network()
            self.model.network.load_state_dict(state["model_state"])
            warm_start = True

        class EpochCheckpoint(Callback):
            def __init__(self, patience_limit, epoch_limit):
                super().__init__()
                self.patience_limit = int(patience_limit) if int(patience_limit) > 0 else None
                self.epoch_limit = int(epoch_limit)

            def on_train_begin(self, logs=None):
                if state["optimizer_state"] is not None:
                    self.trainer._optimizer.load_state_dict(state["optimizer_state"])
                    _restore_rng(torch, state["rng_state"], self.trainer.device_name)

            def on_epoch_end(self, epoch, logs=None):
                current = float(logs["val_logloss"])
                state["epochs_run"] += 1
                state["history"].append({
                    "loss": float(logs["loss"]), "val_logloss": current,
                    "lr": float(logs["lr"]),
                })
                if current < state["best_val_logloss"]:
                    state["best_val_logloss"] = current
                    state["best_epoch"] = state["epochs_run"] - 1
                    state["wait"] = 1
                    state["best_state"] = {
                        key: value.detach().cpu().clone()
                        for key, value in self.trainer.network.state_dict().items()
                    }
                else:
                    if (self.patience_limit is not None
                            and state["wait"] >= self.patience_limit):
                        state["stop_requested"] = True
                    state["wait"] += 1
                state["model_state"] = {
                    key: value.detach().cpu().clone()
                    for key, value in self.trainer.network.state_dict().items()
                }
                state["optimizer_state"] = copy.deepcopy(self.trainer._optimizer.state_dict())
                state["rng_state"] = _rng_checkpoint(torch, self.trainer.device_name)
                state["completed"] = (
                    state["stop_requested"] or state["epochs_run"] >= self.epoch_limit
                )
                _save_checkpoint(checkpoint_dir, state)
                if state["stop_requested"]:
                    self.trainer._stop_training = True

        p = self.params
        remaining_epochs = p["max_epochs"] - state["epochs_run"]
        if not state["completed"] and remaining_epochs > 0:
            callback = EpochCheckpoint(p["patience"], p["max_epochs"])
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", message="No early stopping will be performed")
                self.model.fit(
                    x_train, y_train,
                    eval_set=[(x_val, y_val)], eval_name=["val"], eval_metric=["logloss"],
                    max_epochs=remaining_epochs, patience=0,
                    batch_size=p["batch_size"],
                    virtual_batch_size=p["virtual_batch_size"],
                    callbacks=[callback], warm_start=warm_start,
                    compute_importance=False,
                )

        if state["best_state"] is None:
            raise ValueError("TabNet resume checkpoint has no best validation weights")
        self.model.network.load_state_dict(state["best_state"])
        self.model.network.eval()
        self.model.best_epoch = int(state["best_epoch"])
        self.model.best_cost = float(state["best_val_logloss"])
        self.model.feature_importances_ = self.model._compute_feature_importances(x_train)
        self.training_info_ = {
            "best_epoch": int(state["best_epoch"]),
            "best_val_logloss": float(state["best_val_logloss"]),
            "epochs_run": int(state["epochs_run"]),
        }
        state["model_state"] = {
            key: value.detach().cpu().clone()
            for key, value in self.model.network.state_dict().items()
        }
        _save_checkpoint(checkpoint_dir, state)
        return self

    def _check_X(self, X):
        if self.model is None:
            raise RuntimeError("Model is not fitted")
        if isinstance(X, pd.DataFrame) and self.feature_names_ is not None and list(X.columns) != self.feature_names_:
            raise ValueError("Feature columns differ from the training data")
        return _as_float32(X)

    def predict_proba(self, X):
        return self.model.predict_proba(self._check_X(X))

    def predict(self, X):
        return np.argmax(self.predict_proba(X), axis=1)

    def explain_masks(self, X):
        """Per-row feature importances from TabNet's attention masks, normalised so each row sums to 1."""
        raw, _ = self.model.explain(self._check_X(X))
        raw = np.asarray(raw, dtype=np.float64)
        sums = raw.sum(axis=1, keepdims=True)
        return np.divide(raw, sums, out=np.zeros_like(raw), where=sums > 0)

    @property
    def feature_importances_(self):
        return self.model.feature_importances_

    def save(self, path):
        """Save to `<base>.zip` plus `<base>.json`; `path` may end in .zip or not. Returns the zip path."""
        base = _zip_base(path)
        zip_path = self.model.save_model(base)
        meta = {
            "params": self.params,
            "seed": self.seed,
            "feature_names": self.feature_names_,
            "n_classes": self.n_classes_,
            "training_info": self.training_info_,
        }
        with open(base + ".json", "w") as f:
            json.dump(meta, f, indent=2)
        return zip_path

    @classmethod
    def load(cls, path, device="cpu"):
        from pytorch_tabnet.tab_model import TabNetClassifier

        base = _zip_base(path)
        with open(base + ".json") as f:
            meta = json.load(f)
        obj = cls(seed=meta["seed"], device=device, **meta["params"])
        obj.model = TabNetClassifier(device_name=device)
        obj.model.load_model(base + ".zip")
        obj.feature_names_ = meta["feature_names"]
        obj.n_classes_ = meta["n_classes"]
        obj.training_info_ = meta["training_info"]
        return obj
