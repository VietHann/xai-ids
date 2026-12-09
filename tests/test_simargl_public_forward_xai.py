from pathlib import Path
import sys
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "RoEduNet-SIMARGL2021"))
from public_forward_xai import check_parity, protocol_groups, render_private_html, select_alerts


def test_parity_only_ignores_elapsed_time_and_runner_hash():
    before = {"provenance":{"code_sha256":"old","archive_sha256":"archive"}, "train_seconds":7,
              "threshold":{"threshold":.2}, "test_strict":{"fn":30}}
    replay = {**before, "provenance":{**before["provenance"], "code_sha256":"new"}, "train_seconds":9}
    check_parity(replay,before)
    for change in ({"threshold":{"threshold":.3}}, {"test_strict":{"fn":29}}):
        with pytest.raises(ValueError, match="differs"):
            check_parity({**replay, **change},before)


def test_protocol_group_and_routed_sampling():
    groups=protocol_groups(["duration","PROTOCOL_MAP_tcp","packets","PROTOCOL_MAP_udp"])
    assert groups == [(0,), (2,), (1, 3)]
    sel=select_alerts([1,1,0,0],[.5,.4,.3,.9],.5,np.random.default_rng(101))
    assert sel["true_positive"].tolist()==[0]
    assert sel["false_positive"].tolist()==[3]


def test_html_escapes_sample_and_group_strings():
    page=render_private_html([{"sample_id":"<script>", "stratum":"tp", "attack_score":.9, "raw_margin":2.,
                              "base_margin":.2, "remaining_sum":.3,
                              "top_groups":[{"group":"<div>", "signed_sum":1.5}]}])
    assert "<script>" not in page and "&lt;script&gt;" in page
    assert "<div>" not in page and "&lt;div&gt;" in page
