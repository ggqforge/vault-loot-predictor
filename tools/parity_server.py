#!/usr/bin/env python3
"""Generate golden vault outputs from official Minecraft servers.

This is a developer tool, not needed by the shipped predictor.  It starts a
flat official server, resets the vault sequence, invokes the vault loot table
through /loot insert into a chest, and records the complete item stacks.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from snbt import parse_item_entity_line  # noqa: E402

DEFAULT_SEEDS = [1234567890123456789, -2913569254889641681, 7901234567890123456]
DEFAULT_COUNT = 50

VERSION_CONFIG = {
    "1.21.1": {
        "server_jar": r"C:\Users\ggq\Downloads\vault-feasibility-work\servers\server-1.21.1.jar",
        "java": shutil.which("java") or "java",
        "port": 25701,
    },
    "26.1.2": {
        "server_jar": r"C:\Users\ggq\Downloads\vault-feasibility-work\servers\server-26.1.2.jar",
        "java": r"C:\Users\ggq\AppData\Roaming\.minecraft\runtime\java-runtime-epsilon\bin\java.exe",
        "port": 25702,
    },
}

SEQUENCE_IDS = {
    "normal": "minecraft:chests/trial_chambers/reward",
    "ominous": "minecraft:chests/trial_chambers/reward_ominous",
}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class ServerConsole:
    def __init__(self, java, jar, cwd):
        self.lines = []
        self.lock = threading.Lock()
        self.cond = threading.Condition(self.lock)
        self.proc = subprocess.Popen(
            [java, "-Xms256M", "-Xmx1024M", "-jar", jar, "nogui"],
            cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8",
            errors="replace", bufsize=1,
        )
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        self._response_times = []

    def _read(self):
        try:
            for line in self.proc.stdout:
                line = line.rstrip("\r\n")
                with self.cond:
                    self.lines.append(line)
                    self.cond.notify_all()
        except Exception:
            pass

    def send(self, command):
        self.proc.stdin.write(command + "\n")
        self.proc.stdin.flush()

    def count_since(self, start, needle):
        with self.lock:
            return sum(1 for line in self.lines[start:] if needle in line)

    def wait_for(self, needle, start=0, timeout=180.0, count=1):
        deadline = time.time() + timeout
        with self.cond:
            while True:
                found = [l for l in self.lines[start:] if needle in l]
                if len(found) >= count:
                    return found[count - 1]
                if self.proc.poll() is not None:
                    raise RuntimeError("server exited before output %r:\n%s" %
                                       (needle, "\n".join(self.lines[-40:])))
                remain = deadline - time.time()
                if remain <= 0:
                    raise TimeoutError("timeout waiting for %r; last lines:\n%s" %
                                       (needle, "\n".join(self.lines[-40:])))
                self.cond.wait(min(remain, 1.0))

    def stop(self, timeout=60.0):
        try:
            if self.proc.poll() is None:
                self.send("stop")
                self.proc.wait(timeout=timeout)
        except Exception:
            self.proc.kill()
            self.proc.wait()


def write_server_files(srv_dir, version, jar_path, port, seed):
    os.makedirs(srv_dir, exist_ok=True)
    target_jar = os.path.join(srv_dir, "server.jar")
    if not os.path.exists(target_jar) or os.path.getsize(target_jar) != os.path.getsize(jar_path):
        shutil.copyfile(jar_path, target_jar)
    with open(os.path.join(srv_dir, "eula.txt"), "w", encoding="utf-8") as f:
        f.write("eula=true\n")
    props = f"""server-port={port}
online-mode=false
level-name=world
level-seed={seed}
level-type=minecraft\\:flat
generate-structures=false
view-distance=2
simulation-distance=2
spawn-protection=0
max-players=1
enable-command-block=false
sync-chunk-writes=false
"""
    with open(os.path.join(srv_dir, "server.properties"), "w", encoding="utf-8") as f:
        f.write(props)
    return target_jar


def remove_worlds(srv_dir):
    for name in os.listdir(srv_dir):
        if name.startswith("world") and os.path.isdir(os.path.join(srv_dir, name)):
            shutil.rmtree(os.path.join(srv_dir, name), ignore_errors=True)


def run_combo(version, seed, count, vault_types, log_path=None):
    cfg = VERSION_CONFIG[version]
    jar_path = cfg["server_jar"]
    if not os.path.exists(jar_path):
        raise SystemExit("missing official server jar: " + jar_path)
    if not os.path.exists(cfg["java"]):
        raise SystemExit("missing Java runtime: " + cfg["java"])
    srv_dir = os.path.join(PROJECT_ROOT, "tests", "server-" + version)
    os.makedirs(srv_dir, exist_ok=True)
    remove_worlds(srv_dir)
    target_jar = write_server_files(srv_dir, version, jar_path, cfg["port"], seed)

    console = ServerConsole(cfg["java"], target_jar, srv_dir)
    try:
        console.wait_for("Done (", timeout=240.0)
        baseline = len(console.lines)
        console.send("forceload add 0 0")
        try:
            console.wait_for("Marked chunk", start=baseline, timeout=30.0)
        except Exception:
            console.wait_for("No chunks were marked", start=baseline, timeout=5.0)

        results = []
        marker_counter = 0
        for vault_type in vault_types:
            seq_id = SEQUENCE_IDS[vault_type]
            baseline = len(console.lines)
            console.send("random reset " + seq_id)
            console.wait_for("Reset random sequence", start=baseline, timeout=30.0)
            entries = []
            for index in range(1, count + 1):
                marker_counter += 1
                marker = "VPARITY_%d" % marker_counter
                baseline = len(console.lines)
                console.send("loot spawn 0 100 0 loot " + SEQUENCE_IDS[vault_type])
                console.send("execute as @e[type=item] run data get entity @s Item")
                console.send("say " + marker)
                console.wait_for(marker, start=baseline, timeout=30.0)
                with console.lock:
                    segment = list(console.lines[baseline:])
                items = []
                for line in segment:
                    item = parse_item_entity_line(line)
                    if item is not None:
                        items.append(item)
                # Entity iteration order is not meaningful; compare as a multiset.
                items.sort(key=lambda it: json.dumps(it, ensure_ascii=False, sort_keys=True))
                if not items:
                    raise RuntimeError("no item entities captured for %s seed=%s %s #%d" %
                                       (version, seed, vault_type, index))
                entries.append({"index": index, "items": items})
                console.send("kill @e[type=item]")
            results.append({"seed": seed, "vault": vault_type, "entries": entries})
            print("  %s seed=%s %s: %d entries" % (version, seed, vault_type, len(entries)), flush=True)
        console.send("stop")
        try:
            console.proc.wait(timeout=90.0)
        except subprocess.TimeoutExpired:
            console.proc.kill()
        if log_path:
            os.makedirs(os.path.dirname(log_path), exist_ok=True)
            with open(log_path, "w", encoding="utf-8") as f:
                f.write("\n".join(console.lines))
        return results
    finally:
        console.stop()
        remove_worlds(srv_dir)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", action="append", choices=sorted(VERSION_CONFIG),
                    help="version(s) to run; default both")
    ap.add_argument("--seed", action="append", type=int, help="override seed list")
    ap.add_argument("--count", type=int, default=DEFAULT_COUNT)
    ap.add_argument("--vault", action="append", choices=["normal", "ominous"])
    ap.add_argument("--out-dir", default=os.path.join(PROJECT_ROOT, "tests", "golden"))
    args = ap.parse_args()
    versions = args.version or list(VERSION_CONFIG)
    seeds = args.seed or DEFAULT_SEEDS
    vaults = args.vault or ["normal", "ominous"]

    os.makedirs(args.out_dir, exist_ok=True)
    for version in versions:
        all_results = []
        for seed in seeds:
            log_path = os.path.join(PROJECT_ROOT, "tests", "logs",
                                    "parity-%s-seed%s.log" % (version, seed))
            results = run_combo(version, seed, args.count, vaults, log_path=log_path)
            all_results.extend(results)
        doc = {
            "version": version,
            "server_jar": VERSION_CONFIG[version]["server_jar"],
            "server_jar_sha256": sha256_file(VERSION_CONFIG[version]["server_jar"]),
            "count_per_combo": args.count,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "seeds": seeds,
            "results": all_results,
        }
        out = os.path.join(args.out_dir, "parity-%s.json" % version)
        with open(out, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
        print("wrote", out, "combos", len(all_results), flush=True)


if __name__ == "__main__":
    main()
