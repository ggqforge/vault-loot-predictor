"""Developer-friendly CLI.  The shipped application is GUI-only."""
from __future__ import annotations

import argparse
import json
import sys

from .api import Predictor
from .lang import Language
from .seeds import SeedError, parse_seed


def format_components(components: dict, lang: Language = None) -> str:
    if lang is not None:
        return lang.format_components(components)
    # Fallback (no language data available).
    parts = []
    for key, value in components.items():
        if key.startswith("!"):
            continue
        if key in ("minecraft:enchantments", "minecraft:stored_enchantments"):
            levels = value.get("levels", value) if isinstance(value, dict) else {}
            label = "stored_enchantments" if key.endswith("stored_enchantments") else "enchantments"
            if isinstance(levels, dict) and levels:
                parts.append("%s={%s}" % (label, ", ".join(
                    "%s:%s" % (k.split(":")[-1], v) for k, v in sorted(levels.items()))))
        elif key == "minecraft:potion_contents":
            parts.append("potion=%s" % str(value.get("potion", "")).split(":")[-1])
        elif key == "minecraft:damage":
            parts.append("damage=%s" % value)
        elif key == "minecraft:ominous_bottle_amplifier":
            parts.append("ominous_amplifier=%s" % value)
        else:
            parts.append("%s=%s" % (key, value))
    return "; ".join(parts)


def format_result_text(result: dict, lang: Language = None) -> str:
    if lang is None:
        try:
            lang = Language(result["version"])
        except Exception:
            lang = None
    lines = ["版本: %s  宝库: %s  种子: %s" % (
        result["version"], result.get("vault_label", result["vault"]), result["seed"]), ""]
    for entry in result["entries"]:
        lines.append("#%d %s" % (entry["index"], result.get("vault_label", result["vault"])))
        for item in entry["items"]:
            label = lang.item_label(item["id"], item.get("components")) if lang else item["id"]
            comps = format_components(item.get("components") or {}, lang)
            lines.append("  - %s x%s%s" % (
                label, item["count"], ("  " + comps) if comps else ""))
    find = result.get("find")
    if find:
        label = lang.item_label(find["item"]) if lang else find["item"]
        lines.append("")
        if find["found"]:
            lines.append("查找 %s: 首次出现在第 %d 条；共出现 %d 次（%s）" % (
                label, find["first_index"], find["total_count"],
                ", ".join(str(x) for x in find["entries"][:20])))
        else:
            lines.append("查找 %s: 前 %d 条内未出现" % (label, len(result["entries"])))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Minecraft 试炼密室宝库掉落预测器（命令行/调试用）")
    ap.add_argument("--version", required=True, choices=["1.21.1", "26.1.2"])
    ap.add_argument("--seed", required=True)
    ap.add_argument("--vault", default="ominous", choices=["normal", "reward", "ominous"])
    ap.add_argument("--count", type=int, default=20)
    ap.add_argument("--find", default=None)
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args(argv)
    try:
        seed, _is_text = parse_seed(args.seed)
    except SeedError as e:
        print("种子错误:", e, file=sys.stderr)
        return 2
    predictor = Predictor()
    try:
        result = predictor.predict(args.version, args.vault, seed, args.count, args.find)
        lang = predictor.language(args.version)
    except Exception as e:
        print("错误:", e, file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(format_result_text(result, lang))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
