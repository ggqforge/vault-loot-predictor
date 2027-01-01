#!/usr/bin/env python3
"""Compare the predictor against official-server golden data.

Expected: 2 versions x 2 vault types x 3 seeds x 50 entries = 600 entries.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from vaultloot import __version__  # noqa: E402
from vaultloot.data import DataPack  # noqa: E402
from vaultloot.loot import LootEngine  # noqa: E402


def sort_items(items):
    return sorted(items, key=lambda it: json.dumps(it, ensure_ascii=False, sort_keys=True))


def compare_entries(server_entries, engine_entries):
    if len(server_entries) != len(engine_entries):
        return False, "entry count differs"
    for sa, ea in zip(server_entries, engine_entries):
        if sa.get("index") != ea.get("index"):
            return False, "index mismatch at %r" % (sa.get("index"),)
        if sort_items(sa.get("items", [])) != sort_items(ea.get("items", [])):
            return False, "items mismatch at index %r" % (sa.get("index"),)
    return True, ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--golden-dir", default=os.path.join(ROOT, "tests", "golden"))
    ap.add_argument("--out", default=os.path.join(ROOT, "tests", "acceptance-report.json"))
    args = ap.parse_args()

    report = {
        "tool_version": __version__,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "expected": "2 versions x 2 vault types x 3 seeds x 50 entries = 600 entries",
        "combos": [],
        "total_entries": 0,
        "all_ok": True,
    }
    for version in ("1.21.1", "26.1.2"):
        path = os.path.join(args.golden_dir, "parity-%s.json" % version)
        with open(path, "r", encoding="utf-8") as f:
            golden = json.load(f)
        engine = LootEngine(DataPack(version))
        for res in golden["results"]:
            entries = engine.generate(res["vault"], res["seed"], len(res["entries"]))
            ok, reason = compare_entries(res["entries"], entries)
            record = {
                "version": version,
                "seed": res["seed"],
                "vault": res["vault"],
                "entries": len(res["entries"]),
                "match": ok,
                "reason": reason,
                "server_jar_sha256": golden.get("server_jar_sha256"),
                "server_generated_at": golden.get("generated_at"),
            }
            report["combos"].append(record)
            report["total_entries"] += len(res["entries"])
            if not ok:
                report["all_ok"] = False
            print("%-8s seed=%-21s %-7s entries=%-3d %s" % (
                version, res["seed"], res["vault"], len(res["entries"]),
                "MATCH" if ok else "MISMATCH: " + reason))
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("total entries:", report["total_entries"], "all_ok:", report["all_ok"])
    print("report:", args.out)
    return 0 if report["all_ok"] and report["total_entries"] == 600 else 1


if __name__ == "__main__":
    raise SystemExit(main())
