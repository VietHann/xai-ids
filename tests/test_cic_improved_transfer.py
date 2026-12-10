"""Offline CLI tests; miniature archives and their manifest live only in a temp directory."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile, ZIP_DEFLATED

import numpy as np
import pandas as pd
import pytest

FW = Path(__file__).resolve().parents[1] / "Framework"
sys.path.insert(0, str(FW))
import cic_improved_transfer as t


def checked_run(script, *args, good=True):
    p = subprocess.run([sys.executable, str(script), *map(str,args)], text=True,
                       capture_output=True, env={**os.environ, "OMP_NUM_THREADS":"2"})
    assert (p.returncode == 0) == good, p.stderr
    return p


def mini(tmp):
    # Copy the production CLI with a fixture-specific manifest; production has no bypass flag.
    for n in ("cic_improved_transfer.py","threshold_audit.py"):
        shutil.copy(FW/n,tmp/n)
    spec = {"csv_columns":t.FEATURES+["Label","Attempted Category"],"labels":{}}
    for year, names in (("2017", [*t.TRAIN,t.VALID]), ("2018", ["day-one.csv","day-two.csv"])):
        archive = tmp/(year+".zip")
        spec[year] = {}; spec["labels"][year] = ["BENIGN","Alpha","Alpha - Attempted"]
        with ZipFile(archive,"w",compression=ZIP_DEFLATED) as z:
            for idx,name in enumerate(names):
                y = np.tile([0,1],60)
                attempted = (np.arange(len(y)) % 13 == 0) & (y==0)
                values = np.arange(len(y))+1000*y
                if year=="2018":
                    values = values + 300*idx
                df = pd.DataFrame({f:values for f in t.FEATURES})
                df["Label"] = np.where(y==1,"Alpha",np.where(attempted,"Alpha - Attempted","BENIGN"))
                df["Attempted Category"] = np.where(attempted,1,-1)
                z.writestr(name,df.to_csv(index=False))
                i = z.getinfo(name)
                spec[year][name] = {"rows":len(y),"attempted":int(attempted.sum()),
                                    "benign":int((y==0).sum()-attempted.sum()),
                                    "crc32":f"{i.CRC:08x}","bytes":i.file_size,"compressed_bytes":i.compress_size}
    spec["train_zip_sha256"] = t.digest(tmp/"2017.zip")
    (tmp/"cic_improved_manifest.json").write_text(json.dumps(spec))
    return tmp/"cic_improved_transfer.py"


def test_cli_freeze_score_and_merge(tmp_path):
    s = mini(tmp_path); bundle = tmp_path/"bundle"; z = tmp_path/"2018.zip"
    cal = checked_run(s,"calibrate","--archive",tmp_path/"2017.zip","--bundle",bundle)
    sha = cal.stdout.strip().splitlines()[-1]
    assert sha == hashlib.sha256((bundle/"lock.json").read_bytes()).hexdigest()
    lock = t.read(bundle/"lock.json")
    assert (lock["training_rows"],lock["validation_rows"]) == (480,120)
    assert lock["validation"]["fpr"] <= .01
    checked_run(s,"calibrate","--archive",tmp_path/"2017.zip","--bundle",bundle,good=False)
    checked_run(s,"score","--bundle",bundle,"--archive",z,"--freeze-sha256","bad","--out",tmp_path/"bad",good=False)
    runs = []
    for name in ("day-one.csv","day-two.csv",None):
        o = tmp_path/(str(name)+".json")
        checked_run(s,"score","--bundle",bundle,"--archive",z,"--freeze-sha256",sha,"--out",o,
                    "--chunksize",31,*(["--day",name] if name else []))
        runs.append(o)
    one,two,both = map(t.read,runs)
    assert [r["coverage"] for r in (one,two,both)] == ["partial","partial","full"]
    assert one["micro"]["unseen_in_2017"]["normal"] == one["micro"]["unseen_in_2017"]["attack"] == 0
    assert one["micro"]["unseen_in_2017"]["fpr"] is None
    assert two["micro"]["unseen_in_2017"]["normal"] == 60
    assert both["micro"]["all"]["normal"] == 120 and both["micro"]["without_attempted"]["normal"]==110
    checked_run(s,"merge","--freeze-sha256",sha,"--out",tmp_path/"merged",*runs[:2])
    assert t.read(tmp_path/"merged")["micro"] == both["micro"]
    checked_run(s,"merge","--freeze-sha256",sha,"--out",tmp_path/"overlap",runs[0],runs[0],good=False)
    assert not (tmp_path/"overlap").exists()
    corrupt = t.read(runs[0]); corrupt["days"][0]["metrics"]["all"]["tn"] = -1
    bad = tmp_path/"corrupt.json"; bad.write_text(json.dumps(corrupt))
    checked_run(s,"merge","--freeze-sha256",sha,"--out",tmp_path/"zeroed",bad,good=False)
    assert not (tmp_path/"zeroed").exists()
    (bundle/"model.txt").write_text("changed")
    checked_run(s,"score","--bundle",bundle,"--archive",z,"--freeze-sha256",sha,"--out",tmp_path/"bad",good=False)
    assert not (tmp_path/"bad").exists()


def test_exact_vector_equality_and_conflict():
    x=np.zeros((4,7)); x[1,0]=-0.; x[2,0]=5; x[3,0]=6
    k,b=t.source_index(x,np.array([0,1,1,0],np.uint8))
    q=np.concatenate([x[1:],np.ones((1,7))])
    assert t.lookup(k,b,q).tolist() == [3,2,1,0]
    assert not t.keys(q[:1])[0] == t.keys(np.nextafter(q[:1], 1))[0]


def test_manifest_rejects_wrong_archive_shapes(tmp_path):
    mini(tmp_path); spec=t.read(tmp_path/"cic_improved_manifest.json")
    with ZipFile(tmp_path/"2018.zip") as z:
        with pytest.raises(ValueError,match="names/count"):
            t.verify_directory(z,spec["2017"])
        bad=dict(spec["2018"]); bad["day-one.csv"]={**bad["day-one.csv"],"bytes":0}
        with pytest.raises(ValueError,match="metadata"):
            t.verify_directory(z,bad)
        spec["2018"]["day-two.csv"]["benign"]-=1
        with pytest.raises(ValueError,match="support"):
            list(t.frames(z,"day-two.csv","2018",spec,33))
        spec["labels"]["2018"].remove("Alpha")
        with pytest.raises(ValueError,match="Unknown label"):
            list(t.frames(z,"day-one.csv","2018",spec,13))
