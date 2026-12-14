"""Package trusted five-seed bundles and source for the Colab KernelSHAP runner."""
import argparse
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[1]
SEEDS = (42, 43, 44, 45, 46)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=("nsl-kdd", "cicids-2017"), required=True)
    parser.add_argument("--bundles", type=Path, default=ROOT / ".local" / "runs")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    prefix = "nsl" if args.dataset == "nsl-kdd" else "cic"
    bundles = args.bundles.resolve()
    out = args.out.resolve()
    selected = [bundles / f"{prefix}-seed{seed}" for seed in SEEDS]
    if any(out.is_relative_to(path.resolve()) for path in selected):
        parser.error("Output archive must be outside each model bundle")
    missing = [str(path) for path in selected if not path.is_dir()]
    if missing:
        parser.error("Missing model bundles: " + ", ".join(missing))
    out.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(out, "w:gz") as archive:
        archive.add(ROOT / "Framework", arcname="Framework")
        archive.add(ROOT / "scripts" / "colab_kernelshap_run.py",
                    arcname="scripts/colab_kernelshap_run.py")
        for path in selected:
            archive.add(path, arcname=f".local/runs/{path.name}")
    print(f"Packaged {args.dataset} bundles for seeds {SEEDS} into {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
