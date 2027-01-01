#!/usr/bin/env python3
"""Core unit checks (PRNG vectors from official-server experiments)."""
from __future__ import annotations

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from vaultloot.prng import RandomSequence  # noqa: E402
from vaultloot.lang import Language  # noqa: E402
from vaultloot.seeds import java_string_hash, parse_seed  # noqa: E402


class PrngTests(unittest.TestCase):
    def test_seed_vector_1_21_1_1(self):
        rng = RandomSequence(1234567890123456789,
                             "minecraft:chests/trial_chambers/reward_ominous")
        values = [rng.next_int_bound(b) for b in
                  [100, 100, 100, 100, 100,
                   2147483646, 2147483646, 2147483646, 2147483646, 2147483646]]
        self.assertEqual(values, [71, 69, 22, 57, 55, 55432632, 1278221877,
                                  1694089264, 7723941, 2140562202])
        self.assertEqual(rng.state(), [-2324963898169823912, 8527595128152604130])

    def test_rejection_vector(self):
        rng = RandomSequence(1234567890123456789,
                             "minecraft:chests/trial_chambers/reward_ominous")
        values = [rng.next_int_bound(1073741825) for _ in range(30)]
        self.assertEqual(values[:5], [763668356, 741702885, 245452158, 615053825, 600426654])
        self.assertEqual(values[-3:], [943098486, 124982173, 14458012])
        self.assertEqual(rng.state(), [-5923374497767096223, -5794014532103032382])

    def test_next_float_vector(self):
        rng = RandomSequence(1234567890123456789, "ct:chance")
        self.assertEqual(rng.next_long(), 0xF7375DCF07432FDF)
        rng = RandomSequence(1234567890123456789, "ct:chance")
        self.assertAlmostEqual(rng.next_float(), 0.9656885266304016, places=15)

    def test_versions_identical_prng(self):
        seed = 1234567890123456789
        seq = "minecraft:chests/trial_chambers/reward_ominous"
        values = []
        for _ in range(2):
            rng = RandomSequence(seed, seq)
            values.append([rng.next_int_bound(100) for _ in range(3)])
        self.assertEqual(values[0], values[1])
        rng = RandomSequence(seed, seq)
        self.assertEqual([rng.next_int_bound(b) for b in
                          [100, 100, 100, 2147483646, 2147483646, 2147483646]],
                         [71, 69, 22, 1230107649, 1200853306, 55432632])


class SeedTests(unittest.TestCase):
    def test_numeric(self):
        self.assertEqual(parse_seed(" 123 "), (123, False))
        self.assertEqual(parse_seed("-9223372036854775808"), (-9223372036854775808, False))
        self.assertEqual(parse_seed("9223372036854775807"), (9223372036854775807, False))
        with self.assertRaises(ValueError):
            parse_seed("9223372036854775808")

    def test_text_hash(self):
        self.assertEqual(java_string_hash(""), 0)
        self.assertEqual(java_string_hash("hello"), 99162322)
        self.assertEqual(parse_seed("hello"), (99162322, True))


class LanguageTests(unittest.TestCase):
    def test_zh_cn_items_and_enchantments(self):
        for version in ("1.21.1", "26.1.2"):
            lang = Language(version)
            self.assertEqual(lang.item_name("minecraft:honey_bottle"), "蜂蜜瓶")
            self.assertEqual(lang.item_name("minecraft:iron_axe"), "铁斧")
            self.assertEqual(lang.item_name("minecraft:diamond_block"), "钻石块")
            self.assertEqual(lang.item_name("minecraft:heavy_core"), "沉重核心")
            self.assertEqual(lang.item_name("minecraft:enchanted_book"), "附魔书")
            self.assertEqual(lang.enchantment_display("minecraft:efficiency", 1), "效率 I")
            self.assertEqual(lang.enchantment_display("minecraft:mending", 1), "经验修补")
            self.assertEqual(lang.enchantment_display("minecraft:unbreaking", 2), "耐久 II")
            self.assertEqual(lang.item_name(
                "minecraft:tipped_arrow",
                {"minecraft:potion_contents": {"potion": "minecraft:poison"}}),
                "剧毒之箭")
            self.assertEqual(lang.potion_display("minecraft:strong_slowness"), "缓慢 IV")
            self.assertEqual(lang.format_components({
                "minecraft:enchantments": {"levels": {"minecraft:protection": 2}},
            }), "附魔: 保护 II")

    def test_all_golden_items_have_translations(self):
        import json
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for version in ("1.21.1", "26.1.2"):
            lang = Language(version)
            path = os.path.join(root, "tests", "golden", "parity-%s.json" % version)
            with open(path, "r", encoding="utf-8") as f:
                golden = json.load(f)
            for res in golden["results"]:
                for entry in res["entries"]:
                    for item in entry["items"]:
                        self.assertNotEqual(
                            lang.item_name(item["id"], item.get("components")),
                            item["id"], "untranslated item %s" % item["id"])


if __name__ == "__main__":
    unittest.main()
