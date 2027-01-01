"""Canonical comparison of engine entries against official-server entries."""
from __future__ import annotations

import json


def canonical_item(item):
    comps = {}
    for key, value in (item.get("components") or {}).items():
        # Negative component keys (e.g. "!minecraft:enchantments") are
        # component-removal markers in Minecraft's item patch, not reward data.
        if key.startswith("!"):
            continue
        comps[key] = value
    return {
        "id": item.get("id"),
        "count": item.get("count", 1),
        "components": comps,
    }


def _sort_key(item):
    return json.dumps(canonical_item(item), ensure_ascii=False, sort_keys=True)


def canonical_entries(entries):
    out = []
    for entry in entries:
        out.append({
            "index": entry.get("index"),
            "items": sorted((canonical_item(it) for it in entry.get("items", [])), key=_sort_key),
        })
    return out


def first_difference(server_entries, engine_entries):
    a = canonical_entries(server_entries)
    b = canonical_entries(engine_entries)
    if len(a) != len(b):
        return {"reason": "entry count differs", "server": len(a), "engine": len(b)}
    for sa, ea in zip(a, b):
        if sa != ea:
            return {"reason": "entry differs", "index": sa["index"], "server": sa, "engine": ea}
    return None
