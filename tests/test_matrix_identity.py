"""Adversarially mismatched experiment metadata/receipts; offline generated data only."""
import csv
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

FW = Path(__file__).resolve().parents[1] / "Framework"
sys.path.insert(0,str(FW))

from experiment_identity import DATASETS, SIMARGL2022_CAPTURE_DAYS, check_dataset, simargl2022_inventory
from e2_budget_matrix import ARTIFACTS, epoch_plan, launch_run
from e3_matched_fpr import load_second
from threshold_audit import file_sha256


def dump(p,obj):
    p.write_text(json.dumps(obj))


def dataset(folder,ds,rows=24):
    folder.mkdir()
    name,names=DATASETS[ds]
    dump(folder/"meta.json",{"dataset":name,"class_names":list(names),"normal_class":names[0],
                              "oversample":"none","feature_names":["a","b"]})
    rng=np.random.default_rng(455)
    for split in ("train","val","test"):
        y=np.tile(np.arange(len(names)),rows if split=="train" else 8)
        pd.to_pickle(pd.DataFrame({"a":rng.normal(y),"b":rng.normal(-y)}),folder/f"X_{split}.pkl")
        pd.to_pickle(y,folder/f"Y_{split}.pkl")
    return folder


def cli(script,*args,ok=True):
    result=subprocess.run([sys.executable,str(FW/script),*map(str,args)],capture_output=True,text=True,
                          env={**os.environ,"OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1"})
    assert (result.returncode==0) == ok, result.stdout+result.stderr
    return result


def test_primary_identity_and_malware_flag(tmp_path):
    d=dataset(tmp_path/"d","simargl2021")
    m=check_dataset("simargl2021",d)
    m["class_names"].append("Malware"); dump(d/"meta.json",m)
    with pytest.raises(ValueError,match="identity"): check_dataset("simargl2021",d)
    m["include_malware"]=True; dump(d/"meta.json",m); check_dataset("simargl2021",d)
    m["class_names"][1:3]=reversed(m["class_names"][1:3]); dump(d/"meta.json",m)
    with pytest.raises(ValueError,match="identity"): check_dataset("simargl2021",d)


def test_verified_2022_cannot_use_legacy_alias_or_invent_provenance(tmp_path):
    folder = dataset(tmp_path / "data", "simargl2022")
    meta = json.loads((folder / "meta.json").read_text())
    with pytest.raises(ValueError, match="source identity"):
        check_dataset("simargl2022", folder)
    identity, members = simargl2022_inventory()
    assert len(members) == 19
    meta.update(source_identity=identity, split_policy="capture-day-strict", capture_days=SIMARGL2022_CAPTURE_DAYS)
    dump(folder / "meta.json", meta)
    assert check_dataset("simargl2022", folder)["dataset"] == "SIMARGL2022"
    with pytest.raises(ValueError, match="identity mismatch"):
        check_dataset("simargl2021", folder)
    meta["capture_days"] = {"train": ["2022-03-20"]}
    dump(folder / "meta.json", meta)
    with pytest.raises(ValueError, match="split identity"):
        check_dataset("simargl2022", folder)


def test_dataset_swaps_fail_before_starting_any_jobs(tmp_path):
    n=dataset(tmp_path/"n","nsl-kdd"); c=dataset(tmp_path/"c","cicids-2017")
    out=tmp_path/"out"
    assert "identity mismatch" in cli("e1_matrix.py","--cicids-2017",n,"--out",out,ok=False).stderr
    assert not out.exists()
    assert "identity mismatch" in cli("e2_budget_matrix.py","--nsl-kdd",c,"--cicids-2017",n,
                                       "--out",out,ok=False).stderr
    assert not out.exists()


def test_e1_real_run_rejects_result_from_wrong_dataset(tmp_path):
    n=dataset(tmp_path/"n","nsl-kdd"); out=tmp_path/"out"
    args=["--nsl-kdd",n,"--out",out,"--seeds","42","--models","knn"]
    cli("e1_matrix.py",*args)
    result=out/"nsl-kdd/knn/seed42.json"; current=json.loads(result.read_text())
    for split in ("validation", "test"):
        metrics = current[split]
        by_class = metrics["attack_classes"]
        assert set(by_class) == {"DoS", "Probe", "R2L", "U2R"}
        assert sum(row["support"] for row in by_class.values()) == metrics["n_attack"]
        assert sum(row["fn"] for row in by_class.values()) == metrics["fn"]
    with (out / "classes.csv").open(newline="") as f:
        classes = list(csv.DictReader(f))
    assert len(classes) == 8 and all(row["support"] == "8" for row in classes)
    current["dataset"]="CICIDS-2017"; dump(result,current)
    assert "Mismatched run artifact" in cli("e1_matrix.py",*args,ok=False).stderr
    assert json.loads(result.read_text())["dataset"]=="CICIDS-2017" # no "repair" of bad evidence


def test_e1_attack_stats_only_use_observed_support_and_threshold_ties():
    from e1_stage1_bench import attack_metrics

    report = attack_metrics(np.array([0, 1, 1]), ["Normal", "DoS", "Unknown"], 0,
                            np.array([0.25, 0.49, 0.50]), 0.50)
    assert report["DoS"] == {"support": 2, "fn": 1, "tp": 1, "fnr": 0.5, "recall": 0.5}
    assert report["Unknown"] == {"support": 0, "fn": 0, "tp": 0, "fnr": None, "recall": None}


def test_e2_fresh_resumed_receipts_reject_swaps_damage_and_legacy(tmp_path):
    n=dataset(tmp_path/"n","nsl-kdd"); out=tmp_path/"jobs"; out.mkdir()
    plan=epoch_plan(2048,2048,2)
    counts=96
    suite={"seeds":[42],"tabnet_budget":plan,"data_sha256":{f:file_sha256(n/f) for f in ARTIFACTS},
           "attack_rows":counts,"balanced_rows":counts}
    dump(out/"manifest.json",{"datasets":{"nsl-kdd":suite}})
    args=(FW,out,"nsl-kdd",n,"lgbm","none",42,plan,counts,1)
    first=launch_run(*args)
    d=out/"nsl-kdd/lgbm_none/seed42"; marker=d/"complete.json"
    assert first["binding"]["canonical_dataset"]=="NSL-KDD" and first["metrics"]["dataset"]=="NSL-KDD"
    names=list(DATASETS["nsl-kdd"][1])
    trained, hashes=load_second(out/"nsl-kdd",42,"lgbm","none",names,list(range(1,len(names))))
    assert len(trained.classes_)==len(names)-1 and hashes["model.joblib"]==first["files_sha256"]["model.joblib"]
    original=marker.read_bytes()
    assert launch_run(*args)==first and marker.read_bytes()==original
    for key,value in (("model","tabnet"),("dataset","cicids-2017"),("seed",41),("budget",{"epochs":99})):
        dump(marker,{**first,key:value})
        with pytest.raises(ValueError,match="Resume refused"): launch_run(*args)
    marker.write_bytes(original)
    with pytest.raises(ValueError,match="Resume refused"): launch_run(*args[:-1],2)
    raw=d/"runs/lgbm_none/seed42"
    model=raw/"model.joblib"; clean=model.read_bytes(); model.write_bytes(clean+b"damage")
    with pytest.raises(ValueError,match="Resume refused"): launch_run(*args)
    model.unlink()
    with pytest.raises(ValueError,match="Missing or empty"): launch_run(*args)
    model.write_bytes(clean)
    inp=n/"Y_val.pkl"; clean_input=inp.read_bytes(); inp.write_bytes(clean_input+b"mod")
    with pytest.raises(ValueError,match="manifest"): launch_run(*args)
    inp.write_bytes(clean_input)
    dump(marker,{"seed":42,"model":"lgbm"})
    with pytest.raises(ValueError,match="legacy"): launch_run(*args)
    assert json.loads(marker.read_text())=={"seed":42,"model":"lgbm"}
    marker.unlink()
    with pytest.raises(FileExistsError): launch_run(*args)
    assert file_sha256(model)==first["files_sha256"]["model.joblib"]


def test_managed_paths_refuse_linked_destination_and_keep_unrelated_text(tmp_path):
    from experiment_identity import atomic_text, controlled
    root=tmp_path/"managed"; root.mkdir()
    other=tmp_path/"other"; other.mkdir()
    note=other/"note"; note.write_text("unchanged")
    linked=root/"existing"; linked.symlink_to(other,target_is_directory=True)
    with pytest.raises(ValueError,match="Linked"):
        controlled(root,linked/"note")
    target=root/"summary.csv"; target.symlink_to(note)
    with pytest.raises(ValueError,match="Linked"):
        atomic_text(target,"new",root)
    assert note.read_text()=="unchanged"


def test_e1_partial_matrix_does_not_replace_summary(tmp_path,monkeypatch):
    import e1_matrix
    n=dataset(tmp_path/"n","nsl-kdd"); out=tmp_path/"out"
    monkeypatch.setattr(sys,"argv",["e1_matrix.py","--nsl-kdd",str(n),"--out",str(out),
                         "--seeds","42","43","--models","knn"])
    # Every other job fails; a prior summary is never permission to treat this as complete.
    run=e1_matrix.subprocess.run
    def only_first(argv,**kwargs):
        if argv[argv.index("--seed")+1]=="43":
            (out/"summary.csv").write_text("prior summary\n")
            return subprocess.CompletedProcess(argv,2)
        return run(argv,**kwargs)
    monkeypatch.setattr(e1_matrix.subprocess,"run",only_first)
    with pytest.raises(SystemExit,match="No summary written"):
        e1_matrix.main()
    assert (out/"summary.csv").read_text()=="prior summary\n"
