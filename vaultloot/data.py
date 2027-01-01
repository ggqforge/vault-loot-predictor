"""Version-specific vanilla data loader (loot tables, enchantments, tags)."""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from typing import Dict, FrozenSet, List, Optional, Set, Tuple


def resource_root() -> str:
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# In 1.21.1 the item-enchantments component prints as {levels:{...}}; by
# 26.1.2 it prints as a direct {enchantment: level} compound.
ENCHANT_COMPONENT_STYLE = {
    "1.21.1": "levels",
    "26.1.2": "direct",
}


def normalize_id(value: str) -> str:
    value = value.strip()
    return value if ":" in value else "minecraft:" + value


def split_id(value: str) -> Tuple[str, str]:
    value = normalize_id(value)
    ns, path = value.split(":", 1)
    return ns, path


class DataPack:
    """Loads a data/<version> directory extracted from a client jar."""

    def __init__(self, version: str, data_root: Optional[str] = None):
        self.version = version
        base = data_root or os.path.join(resource_root(), "data")
        self.base = os.path.join(base, version)
        if not os.path.isdir(self.base):
            raise FileNotFoundError("missing data directory for version %s: %s" % (version, self.base))
        self._loot_cache: Dict[str, dict] = {}
        self._ench_cache: Dict[str, "EnchantmentDef"] = {}
        self._tag_cache: Dict[Tuple[str, str], Tuple[str, ...]] = {}
        self._tag_stack: List[Tuple[str, str]] = []
        self._on_random_loot: Optional[List["EnchantmentDef"]] = None
        self.enchantment_component_style = ENCHANT_COMPONENT_STYLE.get(version, "direct")

    # ---- raw file helpers ----
    def _read_json(self, rel_parts) -> dict:
        path = os.path.join(self.base, *rel_parts)
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def loot_table(self, table_id: str) -> dict:
        table_id = normalize_id(table_id)
        if table_id in self._loot_cache:
            return self._loot_cache[table_id]
        ns, path = split_id(table_id)
        parts = path.split("/")
        data = self._read_json(("data", ns, "loot_table", *parts[:-1], parts[-1] + ".json"))
        self._loot_cache[table_id] = data
        return data

    def _load_tag_document(self, kind: str, tag_id: str) -> dict:
        ns, path = split_id(tag_id)
        return self._read_json(("data", ns, "tags", kind, *path.split("/"))[:-1] + (path.split("/")[-1] + ".json",))

    # ---- tags ----
    def resolve_tag(self, kind: str, tag_id: str) -> Tuple[str, ...]:
        """Resolve a tag to an ordered list of full IDs (items/enchantments)."""
        tag_id = normalize_id(tag_id)
        key = (kind, tag_id)
        if key in self._tag_cache:
            return self._tag_cache[key]
        if key in self._tag_stack:
            raise ValueError("cyclic tag reference: %s" % (tag_id,))
        self._tag_stack.append(key)
        try:
            doc = self._load_tag_document(kind, tag_id)
            result: List[str] = []
            seen: Set[str] = set()
            for raw in doc.get("values", []):
                if isinstance(raw, dict):
                    raw = raw.get("id", "")
                raw = str(raw)
                if raw.startswith("#"):
                    entries = self.resolve_tag(kind, raw[1:])
                else:
                    entries = (normalize_id(raw),)
                for entry in entries:
                    if entry not in seen:
                        seen.add(entry)
                        result.append(entry)
            out = tuple(result)
            self._tag_cache[key] = out
            return out
        finally:
            self._tag_stack.pop()

    def item_tag(self, tag_id: str) -> Tuple[str, ...]:
        return self.resolve_tag("item", tag_id)

    def enchantment_tag(self, tag_id: str) -> Tuple[str, ...]:
        return self.resolve_tag("enchantment", tag_id)

    # ---- enchantments ----
    def enchantment(self, enchant_id: str) -> "EnchantmentDef":
        enchant_id = normalize_id(enchant_id)
        if enchant_id in self._ench_cache:
            return self._ench_cache[enchant_id]
        ns, path = split_id(enchant_id)
        doc = self._read_json(("data", ns, "enchantment", *path.split("/"))[:-1] + (path.split("/")[-1] + ".json",))
        min_cost = doc.get("min_cost", {"base": 0, "per_level_above_first": 0})
        max_cost = doc.get("max_cost", {"base": 0, "per_level_above_first": 0})
        supported = self._resolve_holder_set("item", doc.get("supported_items"))
        primary_raw = doc.get("primary_items")
        primary = self._resolve_holder_set("item", primary_raw) if primary_raw is not None else None
        exclusive_raw = doc.get("exclusive_set")
        if exclusive_raw is None:
            exclusive: FrozenSet[str] = frozenset()
        else:
            if isinstance(exclusive_raw, str):
                exclusive = frozenset(self._resolve_holder_set("enchantment", exclusive_raw))
            else:
                exclusive = frozenset(self._resolve_holder_set("enchantment", exclusive_raw))
        info = EnchantmentDef(
            id=enchant_id,
            weight=int(doc.get("weight", 1)),
            max_level=int(doc.get("max_level", 1)),
            min_cost=_base_value(min_cost),
            min_per=_per_level(min_cost),
            max_cost=_base_value(max_cost),
            max_per=_per_level(max_cost),
            supported_items=supported,
            primary_items=primary,
            exclusive=exclusive,
        )
        self._ench_cache[enchant_id] = info
        return info

    def _resolve_holder_set(self, kind: str, raw) -> FrozenSet[str]:
        if raw is None:
            return frozenset()
        if isinstance(raw, str):
            raw_items = [raw]
        elif isinstance(raw, (list, tuple)):
            raw_items = list(raw)
        else:
            raise ValueError("unsupported holder set: %r" % (raw,))
        values: List[str] = []
        for item in raw_items:
            item = str(item)
            if item.startswith("#"):
                values.extend(self.resolve_tag(kind, item[1:]))
            else:
                values.append(normalize_id(item))
        return frozenset(values)

    def on_random_loot(self) -> List["EnchantmentDef"]:
        """Enchantment candidates for #minecraft:on_random_loot, in tag order."""
        if self._on_random_loot is None:
            ids = self.enchantment_tag("minecraft:on_random_loot")
            self._on_random_loot = [self.enchantment(eid) for eid in ids]
        return self._on_random_loot

    def enchantment_ids_for_options(self, options) -> List[str]:
        """Resolve an enchant_randomly 'options' field (list or #tag) to IDs."""
        if isinstance(options, str):
            if options.startswith("#"):
                return list(self.enchantment_tag(options[1:]))
            return [normalize_id(options)]
        if isinstance(options, (list, tuple)):
            result: List[str] = []
            for opt in options:
                if isinstance(opt, str) and opt.startswith("#"):
                    result.extend(self.enchantment_tag(opt[1:]))
                else:
                    result.append(normalize_id(str(opt)))
            return result
        raise ValueError("unsupported enchantment options: %r" % (options,))


def _base_value(raw) -> int:
    if isinstance(raw, dict):
        return int(round(float(raw.get("base", 0))))
    return int(round(float(raw)))


def _per_level(raw) -> int:
    if isinstance(raw, dict):
        return int(round(float(raw.get("per_level_above_first", 0))))
    return 0


@dataclass(frozen=True)
class EnchantmentDef:
    id: str
    weight: int
    max_level: int
    min_cost: int
    min_per: int
    max_cost: int
    max_per: int
    supported_items: FrozenSet[str]
    primary_items: Optional[FrozenSet[str]]
    exclusive: FrozenSet[str]

    def min_cost_at(self, level: int) -> int:
        return self.min_cost + self.min_per * (level - 1)

    def max_cost_at(self, level: int) -> int:
        return self.max_cost + self.max_per * (level - 1)

    def supports(self, item_id: str) -> bool:
        return item_id in self.supported_items

    def is_primary(self, item_id: str) -> bool:
        return self.primary_items is None or item_id in self.primary_items
