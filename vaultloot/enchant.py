"""Data-driven implementation of the 1.21.x loot enchanting functions."""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

from .data import DataPack, EnchantmentDef
from .prng import RandomSequence, _f32

# Item enchantability values used by 1.21.1 and 26.1.2 for the items that can
# appear with enchant_with_levels in the trial-chamber tables.
ENCHANTABILITY: Dict[str, int] = {
    "minecraft:book": 1,
    "minecraft:enchanted_book": 1,
    "minecraft:bow": 1,
    "minecraft:crossbow": 1,
    "minecraft:iron_axe": 14,
    "minecraft:iron_chestplate": 9,
    "minecraft:diamond_axe": 10,
    "minecraft:diamond_chestplate": 10,
}

BOOK_IDS = ("minecraft:book", "minecraft:enchanted_book")


def _java_round(value: float) -> int:
    return int(math.floor(value + 0.5))


class EnchantmentEngine:
    def __init__(self, data: DataPack):
        self.data = data
        self.candidates: List[EnchantmentDef] = data.on_random_loot()
        self._by_id = {ench.id: ench for ench in self.candidates}
        self.component_style = getattr(data, "enchantment_component_style", "direct")

    def enchantment_map(self, stack):
        """Returns the mutable {enchantment_id: level} map for a stack."""
        key = ("minecraft:stored_enchantments"
               if stack.item_id in BOOK_IDS else "minecraft:enchantments")
        component = stack.components.setdefault(key, {})
        if self.component_style == "levels":
            return component.setdefault("levels", {})
        return component

    # ---- helpers ----
    @staticmethod
    def _level_at(ench: EnchantmentDef, cost: int) -> int:
        for level in range(ench.max_level, 0, -1):
            if cost >= ench.min_cost_at(level) and cost <= ench.max_cost_at(level):
                return level
        return 0

    def _can_apply(self, ench: EnchantmentDef, item_id: str) -> bool:
        if item_id in BOOK_IDS:
            return True
        return ench.supports(item_id) and ench.is_primary(item_id)

    @staticmethod
    def compatible(a: EnchantmentDef, b: EnchantmentDef) -> bool:
        if a.id == b.id:
            return False
        return b.id not in a.exclusive and a.id not in b.exclusive

    def _candidates_for_options(self, options) -> List[EnchantmentDef]:
        if options is None:
            return self.candidates
        ids = self.data.enchantment_ids_for_options(options)
        return [self.data.enchantment(eid) for eid in ids]

    def _available(self, item_id: str, cost: int,
                   candidates: Optional[Sequence[EnchantmentDef]] = None
                   ) -> List[Tuple[EnchantmentDef, int]]:
        result: List[Tuple[EnchantmentDef, int]] = []
        for ench in (candidates if candidates is not None else self.candidates):
            if not self._can_apply(ench, item_id):
                continue
            level = self._level_at(ench, cost)
            if level > 0:
                result.append((ench, level))
        return result

    @staticmethod
    def _weighted_pick(entries: Sequence[Tuple[EnchantmentDef, int]],
                       random: RandomSequence) -> Optional[Tuple[EnchantmentDef, int]]:
        if not entries:
            return None
        total = sum(ench.weight for ench, _ in entries)
        choice = random.next_int_bound(total)
        for ench, level in entries:
            choice -= ench.weight
            if choice < 0:
                return (ench, level)
        return None

    # ---- enchant_with_levels ----
    def select_with_levels(self, item_id: str, level: int,
                           random: RandomSequence,
                           options=None) -> List[Tuple[str, int]]:
        enchantability = ENCHANTABILITY.get(item_id, 0)
        if enchantability <= 0:
            return []
        bound = enchantability // 4 + 1
        cost = level + 1 + random.next_int_bound(bound) + random.next_int_bound(bound)
        f1 = random.next_float()
        f2 = random.next_float()
        factor = _f32(_f32(_f32(f1 + f2) - 1.0) * 0.15)
        # Java: j = Math.round((float)j + (float)j * f)
        cost_float = _f32(_f32(float(cost)) + _f32(_f32(float(cost)) * factor))
        cost = max(1, _java_round(cost_float))

        candidates = self._candidates_for_options(options)
        available = self._available(item_id, cost, candidates)
        first = self._weighted_pick(available, random)
        if first is None:
            return []
        picked: List[Tuple[EnchantmentDef, int]] = [first]

        while True:
            if random.next_int_bound(50) > cost:
                break
            if picked:
                last = picked[-1][0]
                available = [(e, lv) for (e, lv) in available if self.compatible(e, last)]
            if not available:
                break
            nxt = self._weighted_pick(available, random)
            if nxt is None:
                break
            picked.append(nxt)
            cost //= 2

        return [(ech.id, lv) for ech, lv in picked]

    # ---- enchant_randomly ----
    def select_randomly(self, item_id: str, options,
                        random: RandomSequence) -> List[Tuple[str, int]]:
        ids = self.data.enchantment_ids_for_options(options)
        eligible: List[EnchantmentDef] = []
        for enchant_id in ids:
            ench = self.data.enchantment(enchant_id)
            if item_id in BOOK_IDS or ench.supports(item_id):
                eligible.append(ench)
        if not eligible:
            return []
        ench = eligible[random.next_int_bound(len(eligible))]
        level = random.next_int_inclusive(1, ench.max_level)
        return [(ench.id, level)]

    # ---- applying enchantments to an item stack ----
    def apply_enchantments(self, stack, enchantments: Sequence[Tuple[str, int]]) -> None:
        """Mutates a vaultloot.loot.ItemStack-like object."""
        if not enchantments:
            return
        if stack.item_id in BOOK_IDS:
            stack.item_id = "minecraft:enchanted_book"
        current = self.enchantment_map(stack)
        for enchant_id, level in enchantments:
            current[enchant_id] = int(level)
