#!/usr/bin/env python3
"""Extract the vanilla data needed by VaultLootPredictor from client jars.

The tool is fully offline and reads only data/ entries from the given jars.
Run from the project root:  python tools/extract_data.py
"""
import hashlib
import json
import os
import shutil
import sys
import zipfile

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_ROOT = os.path.join(PROJECT_ROOT, "data")

# Target versions requested in M0.
JARS = {
    "1.21.1": r"D:\迅雷云盘\PCL 正式版 2.12.1\.minecraft\versions\1\1.jar",
    "26.1.2": r"D:\迅雷云盘\PCL 正式版 2.12.1\.minecraft\versions\26.1.2-Fabric\26.1.2-Fabric.jar",
}

# Official zh_cn language files live in the launcher asset store, not in the
# client jar.  These are the asset-index ids referenced by the target versions.
ASSET_ROOT = r"D:\迅雷云盘\PCL 正式版 2.12.1\.minecraft\assets"
ASSET_INDEXES = {
    "1.21.1": "17",
    "26.1.2": "30",
}

# Everything below is vanilla, version-specific data.
PREFIXES = (
    "data/minecraft/loot_table/chests/trial_chambers/",
    "data/minecraft/enchantment/",
    "data/minecraft/tags/enchantment/",
    "data/minecraft/tags/item/",
)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_version(version, jar_path):
    if not os.path.exists(jar_path):
        raise SystemExit("missing jar: " + jar_path)
    dest = os.path.join(DATA_ROOT, version)
    if os.path.exists(dest):
        shutil.rmtree(dest)
    os.makedirs(dest, exist_ok=True)
    copied = []
    with zipfile.ZipFile(jar_path) as z:
        names = z.namelist()
        for name in names:
            if not any(name.startswith(p) for p in PREFIXES):
                continue
            if name.endswith("/") or not name.endswith(".json"):
                continue
            target = os.path.join(dest, name.replace("/", os.sep))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with z.open(name) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)
            copied.append(name)
        version_json = json.loads(z.read("version.json").decode("utf-8"))
        data_version = version_json.get("world_version")

    # Copy the official Simplified-Chinese language file from the asset store.
    asset_index_id = ASSET_INDEXES[version]
    index_path = os.path.join(ASSET_ROOT, "indexes", asset_index_id + ".json")
    if not os.path.exists(index_path):
        raise SystemExit("missing asset index: " + index_path)
    with open(index_path, "r", encoding="utf-8") as f:
        asset_index = json.load(f)
    lang_obj = asset_index.get("objects", {}).get("minecraft/lang/zh_cn.json")
    if not lang_obj:
        raise SystemExit("zh_cn.json not found in asset index " + asset_index_id)
    lang_src = os.path.join(ASSET_ROOT, "objects", lang_obj["hash"][:2], lang_obj["hash"])
    if not os.path.exists(lang_src):
        raise SystemExit("missing language object: " + lang_src)
    lang_dest = os.path.join(dest, "lang", "zh_cn.json")
    os.makedirs(os.path.dirname(lang_dest), exist_ok=True)
    shutil.copyfile(lang_src, lang_dest)
    language_info = {
        "asset_index": asset_index_id,
        "object": "minecraft/lang/zh_cn.json",
        "sha1": lang_obj["hash"],
        "size": lang_obj["size"],
        "file": "lang/zh_cn.json",
    }

    # Sanity checks: the four root/nested tables for each vault kind must exist.
    required = [
        "data/minecraft/loot_table/chests/trial_chambers/reward.json",
        "data/minecraft/loot_table/chests/trial_chambers/reward_rare.json",
        "data/minecraft/loot_table/chests/trial_chambers/reward_common.json",
        "data/minecraft/loot_table/chests/trial_chambers/reward_unique.json",
        "data/minecraft/loot_table/chests/trial_chambers/reward_ominous.json",
        "data/minecraft/loot_table/chests/trial_chambers/reward_ominous_rare.json",
        "data/minecraft/loot_table/chests/trial_chambers/reward_ominous_common.json",
        "data/minecraft/loot_table/chests/trial_chambers/reward_ominous_unique.json",
        "data/minecraft/tags/enchantment/on_random_loot.json",
    ]
    missing = [r for r in required if not os.path.exists(os.path.join(dest, r))]
    if missing:
        raise SystemExit("jar %s is missing required data: %s" % (version, missing))

    manifest = {
        "version": version,
        "source_jar": jar_path,
        "source_jar_sha256": sha256_file(jar_path),
        "data_version": data_version,
        "files": len(copied),
        "enchantments": len([n for n in copied if n.startswith("data/minecraft/enchantment/")]),
        "item_tags": len([n for n in copied if n.startswith("data/minecraft/tags/item/")]),
        "enchantment_tags": len([n for n in copied if n.startswith("data/minecraft/tags/enchantment/")]),
        "loot_tables": len([n for n in copied if n.startswith("data/minecraft/loot_table/")]),
        "language": language_info,
    }
    with open(os.path.join(dest, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print("extracted %-8s %s  files=%d enchantments=%d loot_tables=%d" %
          (version, data_version, manifest["files"], manifest["enchantments"], manifest["loot_tables"]))


def main():
    os.makedirs(DATA_ROOT, exist_ok=True)
    for version, jar in JARS.items():
        extract_version(version, jar)


if __name__ == "__main__":
    main()
