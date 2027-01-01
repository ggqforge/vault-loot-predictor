"""Official Minecraft zh_cn translations for item/enchantment display."""
from __future__ import annotations

import json
import os
from typing import Dict, Optional

from .data import normalize_id, resource_root

_ROMAN = [
    (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
    (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
    (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
]

# Strong potion levels are the effect amplifier+1; values that are not listed
# default to II.  Only poison and strong_slowness appear in the vault tables.
_STRONG_POTION_LEVEL = {
    "strong_slowness": 4,
    "strong_strength": 2,
    "strong_swiftness": 2,
    "strong_leaping": 2,
    "strong_healing": 2,
    "strong_harming": 2,
    "strong_poison": 2,
    "strong_regeneration": 2,
    "strong_turtle_master": 6,
}


def roman(number: int) -> str:
    if number <= 0:
        return str(number)
    out = []
    n = number
    for value, glyph in _ROMAN:
        while n >= value:
            out.append(glyph)
            n -= value
    return "".join(out)


def _path_of(identifier: str) -> str:
    identifier = normalize_id(identifier)
    return identifier.split(":", 1)[1]


def potion_parts(potion_id: str):
    path = _path_of(potion_id)
    level = 1
    base = path
    if path in _STRONG_POTION_LEVEL:
        base = path[len("strong_"):]
        level = _STRONG_POTION_LEVEL[path]
    elif path.startswith("strong_"):
        base = path[len("strong_"):]
        level = 2
    elif path.startswith("long_"):
        base = path[len("long_"):]
        level = 1
    return base, level


class Language:
    """Per-version translation table, loaded from data/<version>/lang/zh_cn.json."""

    def __init__(self, version: str, data_root: Optional[str] = None):
        self.version = version
        self._data_root = data_root or os.path.join(resource_root(), "data")
        path = os.path.join(self._data_root, version, "lang", "zh_cn.json")
        try:
            with open(path, "r", encoding="utf-8") as f:
                self.translations: Dict[str, str] = json.load(f)
        except Exception:
            self.translations = {}
        self._max_levels: Optional[Dict[str, int]] = None

    # ---- raw lookups ----
    def _get(self, key: str) -> Optional[str]:
        value = self.translations.get(key)
        return value if isinstance(value, str) else None

    def _max_level(self, enchant_id: str) -> int:
        if self._max_levels is None:
            self._max_levels = {}
            root = os.path.join(self._data_root, self.version,
                                "data", "minecraft", "enchantment")
            for dirpath, _dirnames, filenames in os.walk(root):
                for filename in filenames:
                    if not filename.endswith(".json"):
                        continue
                    path = os.path.join(dirpath, filename)
                    rel = os.path.relpath(path, root).replace(os.sep, "/")
                    enchant_id_key = "minecraft:" + rel[:-5]
                    try:
                        with open(path, "r", encoding="utf-8") as f:
                            doc = json.load(f)
                        self._max_levels[enchant_id_key] = int(doc.get("max_level", 1))
                    except Exception:
                        pass
        return self._max_levels.get(normalize_id(enchant_id), 1)

    # ---- public display helpers ----
    def item_name(self, item_id: str, components: Optional[dict] = None) -> str:
        if not item_id:
            return ""
        ident = normalize_id(item_id)
        path = _path_of(ident)
        # Potion-like items use effect-specific display names in vanilla.
        if (components and ident in (
                "minecraft:tipped_arrow", "minecraft:potion",
                "minecraft:splash_potion", "minecraft:lingering_potion")):
            contents = components.get("minecraft:potion_contents")
            if isinstance(contents, dict) and contents.get("potion"):
                base, _level = potion_parts(str(contents["potion"]))
                key_map = {
                    "minecraft:tipped_arrow": "item.minecraft.tipped_arrow.effect.%s",
                    "minecraft:potion": "item.minecraft.potion.effect.%s",
                    "minecraft:splash_potion": "item.minecraft.splash_potion.effect.%s",
                    "minecraft:lingering_potion": "item.minecraft.lingering_potion.effect.%s",
                }
                value = self._get(key_map[ident] % base)
                if value:
                    return value
        if ident.startswith("minecraft:"):
            for key in ("item.minecraft." + path, "block.minecraft." + path):
                value = self._get(key)
                if value:
                    return value
        else:
            ns, p = ident.split(":", 1)
            for key in ("item.%s.%s" % (ns, p), "block.%s.%s" % (ns, p)):
                value = self._get(key)
                if value:
                    return value
        return ident

    def item_label(self, item_id: str, components: Optional[dict] = None) -> str:
        name = self.item_name(item_id, components)
        if name == item_id:
            return item_id
        return "%s (%s)" % (name, item_id)

    def enchantment_name(self, enchant_id: str) -> str:
        ident = normalize_id(enchant_id)
        value = self._get("enchantment.minecraft." + _path_of(ident))
        return value or ident

    def enchantment_display(self, enchant_id: str, level: int) -> str:
        name = self.enchantment_name(enchant_id)
        max_level = self._max_level(enchant_id)
        if max_level > 1:
            return "%s %s" % (name, roman(int(level)))
        return name

    def potion_display(self, potion_id: str) -> str:
        base, level = potion_parts(potion_id)
        name = self._get("effect.minecraft." + base) or "effect.minecraft." + base
        if level > 1:
            return "%s %s" % (name, roman(level))
        return name

    def format_components(self, components: Optional[dict]) -> str:
        if not components:
            return ""
        parts = []
        for key, value in components.items():
            if key.startswith("!"):
                continue
            if key in ("minecraft:enchantments", "minecraft:stored_enchantments"):
                levels = value.get("levels", value) if isinstance(value, dict) else {}
                if isinstance(levels, dict) and levels:
                    label = "书附魔" if key.endswith("stored_enchantments") else "附魔"
                    names = [self.enchantment_display(eid, lv) for eid, lv in levels.items()]
                    parts.append("%s: %s" % (label, "，".join(names)))
            elif key == "minecraft:potion_contents":
                potion = value.get("potion") if isinstance(value, dict) else None
                if potion:
                    parts.append("药水效果: %s" % self.potion_display(str(potion)))
            elif key == "minecraft:damage":
                parts.append("损伤值: %s" % value)
            elif key == "minecraft:ominous_bottle_amplifier":
                try:
                    parts.append("不祥之瓶等级: %s" % roman(int(value) + 1))
                except Exception:
                    parts.append("不祥之瓶强度: %s" % value)
            else:
                text = json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value)
                parts.append("%s: %s" % (key, text))
        return "；".join(parts)
