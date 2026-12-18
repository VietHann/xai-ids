import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import select_e6_iot23_packetization_candidates as selector  # noqa: E402


def zeek_log(rows):
    header = (
        "#separator \\x09\n"
        "#fields\tts\tuid\tid.orig_h\tid.orig_p\tid.resp_h\tid.resp_p\tproto\t"
        "service\tduration\torig_bytes\tresp_bytes\tconn_state\tlocal_orig\t"
        "local_resp\tmissed_bytes\thistory\torig_pkts\torig_ip_bytes\t"
        "resp_pkts\tresp_ip_bytes\ttunnel_parents   label   detailed-label\n"
        "#types\ttime\tstring\taddr\tport\taddr\tport\tenum\tstring\tinterval\t"
        "count\tcount\tstring\tbool\tbool\tcount\tstring\tcount\tcount\t"
        "count\tcount\tset[string]   string   string\n"
    )
    return header + "".join(rows)


def row(index, coarse_label, detailed_label, *, proto="tcp", orig_bytes="10",
        resp_bytes="20", duration="0.5", src_port=None):
    return (
        f"1700000000.{index:06d}\tuid{index}\t192.0.2.10\t{src_port or 40000 + index}"
        f"\t198.51.100.9\t80\t{proto}\thttp\t{duration}\t{orig_bytes}"
        f"\t{resp_bytes}\tSF\t-\t-\t0\tShADadttfF\t2\t100\t2\t100"
        f"\t-   {coarse_label}   {detailed_label}\n"
    )


def test_score_blind_selector_parses_detailed_labels_and_is_deterministic(tmp_path):
    path = tmp_path / "conn.log.labeled"
    path.write_text(
        zeek_log(
            [row(i, "Benign", "-") for i in range(25)]
            + [row(i + 100, "Malicious", "PartOfAHorizontalPortScan") for i in range(25)]
        ),
        encoding="utf-8",
    )

    first = selector.select_candidate_pool(path)
    second = selector.select_candidate_pool(path)

    assert first == second
    assert first["status"] == "candidate_pool_frozen_before_model_scoring"
    assert len(first["candidates_by_binary_label"]["Normal"]) == 25
    assert len(first["candidates_by_binary_label"]["Attack"]) == 25
    assert all(c["binary_label"] == "Attack" for c in first["candidates_by_binary_label"]["Attack"])
    assert all(c["publisher_label"] == "Malicious" for c in first["candidates_by_binary_label"]["Attack"])
    assert all(c["detailed_label"] == "-" for c in first["candidates_by_binary_label"]["Normal"])
    assert first["counts"]["rows_binary_normal"] == 25
    assert first["counts"]["rows_binary_attack"] == 25


def test_selector_rejects_udp_zero_bytes_long_and_overlapping_tuple_rows(tmp_path):
    path = tmp_path / "conn.log.labeled"
    normal = [row(i, "Benign", "-") for i in range(25)]
    attack = [row(i + 100, "Malicious", "DDoS") for i in range(25)]
    extras = [
        row(300, "Malicious", "DDoS", proto="udp"),
        row(301, "Malicious", "DDoS", orig_bytes="0", resp_bytes="0"),
        row(302, "Malicious", "DDoS", duration="121"),
        row(303, "Malicious", "DDoS", src_port=65000),
        row(304, "Malicious", "DDoS", src_port=65000),
    ]
    # The last two rows share a tuple and overlapping time windows; exclude both.
    extras[-1] = extras[-1].replace("1700000000.000304", "1700000000.000303")
    path.write_text(zeek_log(normal + attack + extras), encoding="utf-8")

    manifest = selector.select_candidate_pool(path)
    assert manifest["counts"]["rows_tcp"] == 54
    assert manifest["counts"]["ambiguous_tuple_time_candidates_excluded"] == 2
    assert all(c["tuple"]["src_port"] != 65000
               for c in manifest["candidates_by_binary_label"]["Attack"])


def test_selector_accepts_unhyphenated_iot23_v2_detailedlabel_header(tmp_path):
    path = tmp_path / "conn.log.labeled"
    path.write_text(
        zeek_log([row(1, "Benign", "-")]).replace("detailed-label", "detailedlabel"),
        encoding="utf-8",
    )

    parsed = list(selector._read_zeek_rows(path))

    assert len(parsed) == 1
    assert parsed[0]["label"] == "Benign"
    assert parsed[0]["detailed-label"] == "-"


def test_selector_accepts_legacy_ctu_det_label_header(tmp_path):
    path = tmp_path / "conn.log.labeled"
    path.write_text(
        zeek_log([row(1, "Malicious", "DDoS")]).replace(
            "detailed-label", "det_label"
        ),
        encoding="utf-8",
    )

    parsed = list(selector._read_zeek_rows(path))

    assert len(parsed) == 1
    assert parsed[0]["label"] == "Malicious"
    assert parsed[0]["detailed-label"] == "DDoS"
