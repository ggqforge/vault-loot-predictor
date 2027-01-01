#!/usr/bin/env python3
"""Entry point for VaultLootPredictor.

Normal use launches the Tkinter GUI.  ``--selftest <out.json>`` is used by
the build/verification scripts to exercise the bundled engine without user
interaction (the shipped exe is a windowed program).
"""
from __future__ import annotations

import json
import os
import sys
import time


def _selftest(out_path: str) -> int:
    from vaultloot import __version__
    from vaultloot.api import Predictor

    predictor = Predictor()
    seed = 1234567890123456789
    started = time.time()
    results = []
    localization = {}
    for version in ("1.21.1", "26.1.2"):
        lang = predictor.language(version)
        localization[version] = {
            "item": lang.item_name("minecraft:honey_bottle"),
            "item_iron_axe": lang.item_name("minecraft:iron_axe"),
            "enchantment": lang.enchantment_display("minecraft:efficiency", 1),
            "potion": lang.potion_display("minecraft:strong_slowness"),
            "tipped_arrow": lang.item_name(
                "minecraft:tipped_arrow",
                {"minecraft:potion_contents": {"potion": "minecraft:poison"}}),
        }
        for vault in ("normal", "ominous"):
            result = predictor.predict(version, vault, seed, 5)
            results.append({
                "version": version,
                "vault": vault,
                "entries": result["entries"],
            })
    doc = {
        "tool": "VaultLootPredictor",
        "tool_version": __version__,
        "selftest": True,
        "seed": seed,
        "count": 5,
        "elapsed_seconds": round(time.time() - started, 4),
        "localization": localization,
        "results": results,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    return 0


def main() -> int:
    if len(sys.argv) >= 2 and sys.argv[1] == "--selftest":
        out_path = sys.argv[2] if len(sys.argv) >= 3 else "vaultloot-selftest.json"
        return _selftest(out_path)
    from vaultloot.gui import main as gui_main
    gui_main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
