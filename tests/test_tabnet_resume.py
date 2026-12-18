import sys
from pathlib import Path

import numpy as np
import pytest

FW = Path(__file__).resolve().parents[1] / "Framework"
sys.path.insert(0, str(FW))

from tabnet_model import TabNetModel, _load_checkpoint, _save_checkpoint


def _data():
    rng = np.random.default_rng(20261219)
    x_train = rng.normal(size=(256, 4)).astype(np.float32)
    x_val = rng.normal(size=(64, 4)).astype(np.float32)
    y_train = (x_train[:, 0] + 0.25 * x_train[:, 1] > 0).astype(np.int64)
    y_val = (x_val[:, 0] + 0.25 * x_val[:, 1] > 0).astype(np.int64)
    assert set(np.unique(y_train)) == {0, 1}
    assert set(np.unique(y_val)) == {0, 1}
    return x_train, y_train, x_val, y_val


def _model(seed=42):
    return TabNetModel(seed=seed, device="cpu", verbose=0, n_d=4, n_a=4, n_steps=2,
                       batch_size=64, virtual_batch_size=32, max_epochs=4, patience=20)


def test_epoch_resume_matches_uninterrupted_tabnet(monkeypatch, tmp_path):
    import torch
    from pytorch_tabnet.abstract_model import TabModel

    previous_threads = torch.get_num_threads()
    torch.set_num_threads(1)
    try:
        x_train, y_train, x_val, y_val = _data()
        uninterrupted = _model().fit(x_train, y_train, x_val, y_val)

        original_train_epoch = TabModel._train_epoch
        calls = {"count": 0}

        def fail_before_third_epoch(model, loader):
            calls["count"] += 1
            if calls["count"] == 3:
                raise RuntimeError("simulated process interruption between epochs")
            return original_train_epoch(model, loader)

        monkeypatch.setattr(TabModel, "_train_epoch", fail_before_third_epoch)
        checkpoint_dir = tmp_path / "tabnet-checkpoint"
        with pytest.raises(RuntimeError, match="simulated process interruption"):
            _model().fit_resumable(x_train, y_train, x_val, y_val, checkpoint_dir)
        assert list(checkpoint_dir.glob("checkpoint-*.pt"))
        assert (checkpoint_dir / "checkpoint.json").is_file()

        monkeypatch.setattr(TabModel, "_train_epoch", original_train_epoch)
        resumed = _model().fit_resumable(x_train, y_train, x_val, y_val, checkpoint_dir)
        np.testing.assert_array_equal(
            uninterrupted.predict_proba(x_val), resumed.predict_proba(x_val)
        )
        assert uninterrupted.training_info_ == resumed.training_info_

        completed_again = _model().fit_resumable(x_train, y_train, x_val, y_val, checkpoint_dir)
        np.testing.assert_array_equal(resumed.predict_proba(x_val), completed_again.predict_proba(x_val))
        assert resumed.training_info_ == completed_again.training_info_
    finally:
        torch.set_num_threads(previous_threads)


def test_tabnet_resume_rejects_changed_data_or_recipe(tmp_path):
    x_train, y_train, x_val, y_val = _data()
    checkpoint_dir = tmp_path / "tabnet-checkpoint"
    _model().fit_resumable(x_train, y_train, x_val, y_val, checkpoint_dir)

    changed = x_train.copy()
    changed[0, 0] += 1
    with pytest.raises(ValueError, match="identity mismatch"):
        _model().fit_resumable(changed, y_train, x_val, y_val, checkpoint_dir)
    with pytest.raises(ValueError, match="identity mismatch"):
        _model(seed=43).fit_resumable(x_train, y_train, x_val, y_val, checkpoint_dir)


def test_checkpoint_receipt_update_failure_keeps_previous_epoch_loadable(monkeypatch, tmp_path):
    import os
    import torch
    import tabnet_model

    checkpoint_dir = tmp_path / "tabnet-checkpoint"
    identity = {"schema_version": 1, "seed": 42}
    _save_checkpoint(checkpoint_dir, {"identity": identity, "epochs_run": 1})
    original_replace = os.replace

    def fail_receipt_replace(source, destination):
        if os.fspath(destination).endswith("checkpoint.json"):
            raise OSError("simulated power loss before receipt commit")
        return original_replace(source, destination)

    monkeypatch.setattr(tabnet_model.os, "replace", fail_receipt_replace)
    with pytest.raises(OSError, match="simulated power loss"):
        _save_checkpoint(checkpoint_dir, {"identity": identity, "epochs_run": 2})

    restored = _load_checkpoint(checkpoint_dir, identity, torch)
    assert restored["epochs_run"] == 1
