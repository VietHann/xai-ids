"""Run the locked NSL-KDD Stage 2 KernelSHAP audit on a Colab GPU VM."""
import json
import runpy
import subprocess
import sys
import tarfile
from pathlib import Path


ARCHIVE = Path("/content/xaiids-kernelshap-input.tar.gz")
ROOT = Path("/content/xaiids-kernelshap")


def main():
    if not ARCHIVE.is_file():
        raise SystemExit(f"Missing uploaded input archive: {ARCHIVE}")
    ROOT.mkdir(parents=True, exist_ok=True)
    with tarfile.open(ARCHIVE, "r:gz") as archive:
        root = ROOT.resolve()
        for member in archive.getmembers():
            target = (ROOT / member.name).resolve()
            if target != root and root not in target.parents:
                raise ValueError(f"Unsafe archive member: {member.name}")
        archive.extractall(ROOT)

    subprocess.run(
        [sys.executable, "-m", "pip", "install", "shap==0.50.0", "lime==0.2.0.1",
         "pytorch-tabnet==4.1.0"],
        check=True,
    )
    sys.path.insert(0, str(ROOT / "Framework"))
    script = ROOT / "Framework" / "stage2_kernelshap_audit.py"
    output = ROOT / "stage2-kernelshap-nsl-stratified-seed42.json"
    sys.argv = [
        str(script), "--bundle", str(ROOT / ".local" / "runs" / "nsl-seed42"),
        "--out", str(output), "--device", "cuda", "--attacks-per-true-class", "25",
    ]
    runpy.run_path(script, run_name="__main__")
    report = json.loads(output.read_text())
    print(json.dumps({"output": str(output), "runtime": report["runtime"],
                      "alerts": report["alerts"], "by_true_label": report["by_true_label"],
                      "by_predicted_attack_class": report["by_predicted_attack_class"]}))


if __name__ == "__main__":
    main()
