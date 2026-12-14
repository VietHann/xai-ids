#!/usr/bin/env python3
"""Inspect, wait for, or stop detached local Core XAI jobs."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Framework"))
from core_job import TERMINAL_STATES, mark_interrupted, read_job, update_job, utc_now


def container_running(name):
    result = subprocess.run(["docker", "inspect", "--format", "{{.State.Running}}", name],
                            capture_output=True, text=True)
    return result.returncode == 0 and result.stdout.strip() == "true"


def status(path):
    receipt = read_job(path)
    if receipt["state"] == "running" and not container_running(receipt["container"]):
        receipt = mark_interrupted(path, "Worker container exited before writing a terminal receipt")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
    return 1 if receipt["state"] in {"failed", "interrupted", "cancelled"} else 0


def wait_for_detections(path, container, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if Path(path).exists():
            receipt = read_job(path)
            if receipt.get("container") != container:
                raise ValueError("Job receipt container does not match the launched worker")
            if receipt.get("phase") in {"explanations", "completed"}:
                print(json.dumps({"state": receipt["state"], "phase": receipt["phase"],
                                  "detections_json": receipt["detections_json"],
                                  "detection_counts": receipt.get("detection_counts")}, ensure_ascii=False))
                return 0
            if receipt["state"] in TERMINAL_STATES:
                print(json.dumps(receipt, ensure_ascii=False, indent=2), file=sys.stderr)
                return 1
        elif not container_running(container):
            print("Async worker exited before creating its status receipt", file=sys.stderr)
            return 1
        time.sleep(0.25)
    print(f"Timed out waiting for detections; inspect with scripts/local.sh xai-status {path}", file=sys.stderr)
    return 1


def stop(path):
    receipt = read_job(path)
    if receipt["state"] in TERMINAL_STATES:
        print(json.dumps(receipt, ensure_ascii=False, indent=2))
        return 0
    name = receipt["container"]
    if container_running(name):
        subprocess.run(["docker", "stop", "--time", "5", name], check=True, capture_output=True, text=True)
    try:
        receipt = update_job(path, state="cancelled", phase="cancelled", cancelled_at=utc_now(),
                             error="Cancelled by scripts/local.sh xai-stop")
    except ValueError:
        # The worker may have completed while Docker was stopping it.
        receipt = read_job(path)
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("status", "stop"):
        sub = subparsers.add_parser(command)
        sub.add_argument("--status", required=True, type=Path)
    wait = subparsers.add_parser("wait")
    wait.add_argument("--status", required=True, type=Path)
    wait.add_argument("--container", required=True)
    wait.add_argument("--timeout", type=int, default=3600)
    args = parser.parse_args()
    if args.command == "status":
        return status(args.status)
    if args.command == "stop":
        return stop(args.status)
    return wait_for_detections(args.status, args.container, args.timeout)


if __name__ == "__main__":
    raise SystemExit(main())
