"""NSL label and oversampling IDs follow the declared class-name order."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "Framework"))

from NSL_preprossing import (  # noqa: E402
    ATTACK_MAP,
    CLASS_NAMES,
    CLASS_TO_ID,
    capped_oversampling_strategy,
)


def test_nsl_attack_labels_are_derived_from_class_names():
    assert ATTACK_MAP["normal"] == CLASS_TO_ID["Normal"]
    assert ATTACK_MAP["neptune"] == CLASS_TO_ID["DoS"]
    assert ATTACK_MAP["nmap"] == CLASS_TO_ID["Probe"]
    assert ATTACK_MAP["ftp_write"] == CLASS_TO_ID["R2L"]
    assert ATTACK_MAP["buffer_overflow"] == CLASS_TO_ID["U2R"]
    assert set(ATTACK_MAP.values()) == set(range(len(CLASS_NAMES)))


def test_capped_oversampling_tracks_class_names_when_order_changes():
    reordered = ["U2R", "Normal", "R2L", "Probe", "DoS"]
    counts = {index: 10 for index in range(len(reordered))}
    strategy = capped_oversampling_strategy(counts, reordered)

    assert strategy[reordered.index("R2L")] == 5000
    assert strategy[reordered.index("U2R")] == 2000
    for class_name in ("Normal", "DoS", "Probe"):
        assert strategy[reordered.index(class_name)] == 10
