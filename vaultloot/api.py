"""High-level prediction API used by both the GUI and the CLI."""
from __future__ import annotations

import threading
from typing import Dict, List, Optional

from . import __version__
from .data import DataPack, normalize_id
from .lang import Language
from .loot import LootEngine

VAULT_LABELS = {
    "normal": "普通宝库",
    "reward": "普通宝库",
    "ominous": "不祥宝库",
}
VAULT_TYPE_IDS = {"normal": "normal", "reward": "normal", "ominous": "ominous"}


class Predictor:
    def __init__(self, data_root: Optional[str] = None):
        self.data_root = data_root
        self._engines: Dict[str, LootEngine] = {}
        self._languages: Dict[str, Language] = {}
        self._lock = threading.Lock()

    def engine(self, version: str) -> LootEngine:
        with self._lock:
            engine = self._engines.get(version)
            if engine is None:
                engine = LootEngine(DataPack(version, data_root=self.data_root))
                self._engines[version] = engine
            return engine

    def language(self, version: str) -> Language:
        with self._lock:
            language = self._languages.get(version)
            if language is None:
                language = Language(version, data_root=self.data_root)
                self._languages[version] = language
            return language

    def predict(self, version: str, vault_type: str, seed: int,
                count: int, find_item: Optional[str] = None) -> dict:
        if vault_type not in VAULT_TYPE_IDS:
            raise ValueError("未知宝库类型: %r" % (vault_type,))
        vault = VAULT_TYPE_IDS[vault_type]
        if count < 1 or count > 1000:
            raise ValueError("条目数必须在 1~1000 之间")
        entries = self.engine(version).generate(vault, seed, count)
        result = {
            "tool": "VaultLootPredictor",
            "tool_version": __version__,
            "version": version,
            "seed": int(seed),
            "vault": vault,
            "vault_label": VAULT_LABELS[vault],
            "count": count,
            "entries": entries,
        }
        if find_item:
            result["find"] = self._find(entries, find_item)
        return result

    @staticmethod
    def _find(entries: List[dict], query: str) -> dict:
        target = normalize_id(query)
        first_index = None
        total = 0
        matches = []
        for entry in entries:
            found = False
            for item in entry.get("items", []):
                if item.get("id") == target:
                    found = True
                    total += int(item.get("count", 1))
            if found:
                matches.append(entry["index"])
                if first_index is None:
                    first_index = entry["index"]
        return {
            "query": query,
            "item": target,
            "found": first_index is not None,
            "first_index": first_index,
            "total_count": total,
            "entries": matches,
        }
