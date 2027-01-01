"""Vanilla loot-table interpreter for the trial-chamber vault tables."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from .data import DataPack, normalize_id
from .enchant import EnchantmentEngine
from .prng import RandomSequence

ROOT_TABLES = {
    "normal": "minecraft:chests/trial_chambers/reward",
    "reward": "minecraft:chests/trial_chambers/reward",
    "ominous": "minecraft:chests/trial_chambers/reward_ominous",
}

# Default max durability values needed by set_damage.  Only shield occurs with
# set_damage in the vault tables, but the map is easy to extend.
MAX_DAMAGE = {
    "minecraft:shield": 336,
}


class UnsupportedDataError(Exception):
    pass


@dataclass
class ItemStack:
    item_id: str
    count: int = 1
    components: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "id": self.item_id,
            "count": self.count,
            "components": self.components,
        }


class LootEngine:
    def __init__(self, data: DataPack):
        self.data = data
        self.enchants = EnchantmentEngine(data)

    # ---- public API ----
    def generate(self, vault_type: str, seed: int, count: int) -> List[dict]:
        if vault_type not in ROOT_TABLES:
            raise ValueError("unknown vault type: %r" % (vault_type,))
        if count < 0:
            raise ValueError("count must be >= 0")
        root_id = ROOT_TABLES[vault_type]
        root = self.data.loot_table(root_id)
        sequence_id = root.get("random_sequence")
        if not sequence_id:
            raise UnsupportedDataError("loot table %s has no random_sequence" % root_id)
        random = RandomSequence(seed, sequence_id)
        entries = []
        for index in range(1, count + 1):
            stacks = self._process_table(root, random)
            entries.append({
                "index": index,
                "items": [stack.to_dict() for stack in stacks],
            })
        return entries

    # ---- table / pool / entry ----
    def _process_table(self, table: dict, random: RandomSequence) -> List[ItemStack]:
        output: List[ItemStack] = []
        for pool in table.get("pools", []):
            self._process_pool(pool, random, output)
        return output

    def _process_pool(self, pool: dict, random: RandomSequence,
                      output: List[ItemStack]) -> None:
        if not self._check_conditions(pool.get("conditions"), random):
            return
        if pool.get("functions"):
            raise UnsupportedDataError("pool-level functions are not supported")
        rolls = self._number_int(pool.get("rolls", 1.0), random)
        bonus_raw = pool.get("bonus_rolls", 0.0)
        # The vault context uses luck 0; constant bonus_rolls=0 consumes no RNG.
        bonus = math.floor(self._number_float(bonus_raw, random) * 0.0)
        total_rolls = rolls + bonus
        eligible = self._eligible_entries(pool.get("entries", []), random)
        for _ in range(total_rolls):
            if not eligible:
                break
            entry = self._choose_entry(eligible, random)
            self._process_entry(entry, random, output)

    def _eligible_entries(self, entries: Sequence[dict],
                          random: RandomSequence) -> List[dict]:
        result: List[dict] = []
        for entry in entries:
            if self._check_conditions(entry.get("conditions"), random):
                result.append(entry)
        return result

    @staticmethod
    def _choose_entry(entries: Sequence[dict], random: RandomSequence) -> dict:
        if len(entries) == 1:
            return entries[0]
        total = sum(int(entry.get("weight", 1)) for entry in entries)
        choice = random.next_int_bound(total)
        for entry in entries:
            choice -= int(entry.get("weight", 1))
            if choice < 0:
                return entry
        raise AssertionError("weighted entry selection failed")

    def _process_entry(self, entry: dict, random: RandomSequence,
                       output: List[ItemStack]) -> None:
        entry_type = entry.get("type")
        if entry_type == "minecraft:empty":
            return
        if entry_type == "minecraft:item":
            stack = ItemStack(normalize_id(entry["name"]), 1, {})
            self._apply_functions(entry.get("functions", []), stack, random)
            if stack.count > 0:
                output.append(stack)
            return
        if entry_type == "minecraft:loot_table":
            child_id = normalize_id(entry["value"])
            child = self.data.loot_table(child_id)
            child_items = self._process_table(child, random)
            functions = entry.get("functions", [])
            if functions:
                for stack in child_items:
                    self._apply_functions(functions, stack, random)
            output.extend(stack for stack in child_items if stack.count > 0)
            return
        raise UnsupportedDataError("unsupported loot entry type: %r" % (entry_type,))

    # ---- conditions ----
    def _check_conditions(self, conditions, random: RandomSequence) -> bool:
        if not conditions:
            return True
        if isinstance(conditions, dict):
            conditions = [conditions]
        for condition in conditions:
            cond_type = condition.get("condition") or condition.get("type")
            if cond_type == "minecraft:random_chance":
                chance = float(condition.get("chance", 0.0))
                if not (random.next_float() < chance):
                    return False
            else:
                raise UnsupportedDataError("unsupported condition: %r" % (cond_type,))
        return True

    # ---- number providers ----
    @staticmethod
    def _provider_parts(provider) -> tuple:
        if isinstance(provider, (int, float)):
            return ("minecraft:constant", provider)
        if not isinstance(provider, dict):
            raise UnsupportedDataError("unsupported number provider: %r" % (provider,))
        ptype = provider.get("type", "minecraft:constant")
        if ptype == "minecraft:constant":
            return (ptype, provider.get("value", 0))
        if ptype == "minecraft:uniform":
            return (ptype, (provider.get("min", 0), provider.get("max", 0)))
        raise UnsupportedDataError("unsupported number provider type: %r" % (ptype,))

    def _number_int(self, provider, random: RandomSequence) -> int:
        kind, value = self._provider_parts(provider)
        if kind == "minecraft:constant":
            return math.floor(float(value))
        low, high = value
        low_i = math.floor(float(low))
        high_i = math.floor(float(high))
        if low_i >= high_i:
            return low_i
        return random.next_int_inclusive(low_i, high_i)

    def _number_float(self, provider, random: RandomSequence) -> float:
        kind, value = self._provider_parts(provider)
        if kind == "minecraft:constant":
            return float(value)
        low, high = value
        low_f = float(low)
        high_f = float(high)
        if low_f >= high_f:
            return low_f
        return random.next_float_between(low_f, high_f)

    # ---- loot functions ----
    def _apply_functions(self, functions, stack: ItemStack,
                         random: RandomSequence) -> None:
        for function in functions or []:
            if function.get("conditions") and not self._check_conditions(function["conditions"], random):
                continue
            ftype = function.get("function") or function.get("type")
            handler = getattr(self, "_fn_" + ftype.replace("minecraft:", ""), None)
            if handler is None:
                raise UnsupportedDataError("unsupported loot function: %r" % (ftype,))
            handler(function, stack, random)

    def _fn_set_count(self, function, stack: ItemStack, random: RandomSequence) -> None:
        value = self._number_int(function.get("count", 1), random)
        if function.get("add", False):
            stack.count += value
        else:
            stack.count = value

    def _fn_set_damage(self, function, stack: ItemStack, random: RandomSequence) -> None:
        value = self._number_float(function.get("damage", 0.0), random)
        max_damage = MAX_DAMAGE.get(stack.item_id)
        if max_damage is None:
            raise UnsupportedDataError("set_damage on unsupported item: %s" % stack.item_id)
        if function.get("add", False):
            current = int(stack.components.get("minecraft:damage", 0))
            damage = current + math.floor(max_damage * value)
        else:
            # Vanilla SetItemDamageFunction: floor((1 - damageFraction) * maxDamage)
            damage = math.floor((1.0 - value) * max_damage)
        damage = max(0, min(damage, max_damage - 1))
        stack.components["minecraft:damage"] = damage

    def _fn_set_potion(self, function, stack: ItemStack, random: RandomSequence) -> None:
        stack.components["minecraft:potion_contents"] = {
            "potion": normalize_id(function["id"])
        }

    def _fn_set_ominous_bottle_amplifier(self, function, stack: ItemStack,
                                         random: RandomSequence) -> None:
        value = self._number_int(function.get("amplifier", 0), random)
        # Amplifier 0 is the component default and is not emitted as a patch
        # by the server; keep our canonical output consistent with that.
        if value == 0:
            stack.components.pop("minecraft:ominous_bottle_amplifier", None)
        else:
            stack.components["minecraft:ominous_bottle_amplifier"] = value

    def _fn_set_enchantments(self, function, stack: ItemStack,
                             random: RandomSequence) -> None:
        mapping = function.get("enchantments", {})
        add = bool(function.get("add", True))
        was_plain_book = stack.item_id == "minecraft:book"
        if stack.item_id in ("minecraft:book", "minecraft:enchanted_book"):
            stack.item_id = "minecraft:enchanted_book"
        current = self.enchants.enchantment_map(stack)
        for enchant_id, provider in mapping.items():
            enchant_id = normalize_id(enchant_id)
            level = self._number_int(provider, random)
            if add and enchant_id in current:
                current[enchant_id] = int(current[enchant_id]) + level
            else:
                current[enchant_id] = level
        if was_plain_book and self.enchants.component_style == "levels":
            # 1.21.1's set_enchantments converts a plain book into an
            # enchanted book and patches out the enchantments component.
            stack.components["!minecraft:enchantments"] = {}

    def _fn_enchant_randomly(self, function, stack: ItemStack,
                             random: RandomSequence) -> None:
        result = self.enchants.select_randomly(
            stack.item_id, function.get("options"), random)
        self.enchants.apply_enchantments(stack, result)

    def _fn_enchant_with_levels(self, function, stack: ItemStack,
                                random: RandomSequence) -> None:
        level = self._number_int(function.get("levels", 0), random)
        options = function.get("options")
        result = self.enchants.select_with_levels(
            stack.item_id, level, random, options=options)
        self.enchants.apply_enchantments(stack, result)
