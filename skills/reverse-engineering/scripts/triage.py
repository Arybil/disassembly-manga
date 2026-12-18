#!/usr/bin/env python3
"""Binary triage helper: type, arch, protections, imports, keyword strings, entropy.

Usage: python3 triage.py <binary> [--json] [--strings N]
Dependency: binutils (file/readelf/nm/strings) in PATH; stdlib only otherwise.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

KEYWORDS = ("flag", "pass", "secret", "correct", "wrong", "key", "token", "win",
            "success", "fail", "input", "denied", "granted", "nonce", "license")


def run(cmd: list[str], timeout: int = 60) -> str:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.stdout + p.stderr
    except Exception as e:  # noqa: BLE001
        return f"<error: {e}>"


def entropy(data: bytes) -> float:
    if not data:
        return 0.0
    c = Counter(data)
    n = len(data)
    return -sum((v / n) * math.log2(v / n) for v in c.values())


def section_bytes(path: Path, name: str):
    """Return (offset, size) of a section via readelf -SW."""
    out = run(["readelf", "-SW", str(path)])
    for line in out.splitlines():
        # [Nr] Name Type Address Off Size ...
        m = re.match(r"\s*\[\s*\d+\]\s+(\S+)\s+\S+\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)", line)
        if m and m.group(1) == name:
            return int(m.group(3), 16), int(m.group(4), 16)
    return None


def triage(path: Path) -> dict:
    info: dict = {"path": str(path), "size": path.stat().st_size}
    info["file"] = run(["file", "-b", str(path)]).strip()

    hdr = run(["readelf", "-hW", str(path)])
    for key, label in (("Class", "class"), ("Type", "type"), ("Machine", "machine")):
        m = re.search(rf"^\s*{key}:\s*(.+)$", hdr, re.M)
        if m:
            info[label] = m.group(1).strip()
    m = re.search(r"Entry point address:\s*(0x[0-9a-fA-F]+)", hdr)
    info["entry"] = m.group(1) if m else None

    seg = run(["readelf", "-lW", str(path)])
    info["nx"] = not bool(re.search(r"GNU_STACK\s+.*\bRWE\b", seg))
    info["relro"] = "GNU_RELRO" in seg
    dyn = run(["readelf", "-dW", str(path)])
    info["bind_now"] = "BIND_NOW" in dyn or "FLAGS_1" in dyn and "NOW" in dyn
    info["pie"] = info.get("type", "").startswith("DYN")

    syms = run(["nm", "-an", str(path)])
    info["canary"] = "__stack_chk_fail" in syms
    info["stripped"] = "no symbols" in syms.lower()

    dsym = run(["readelf", "--dyn-syms", "-W", str(path)])
    imports = []
    for line in dsym.splitlines():
        # Num: Value Size Type Bind Vis Ndx Name
        m = re.match(r"\s*\d+:\s+[0-9a-fA-F]+\s+\d+\s+\S+\s+\S+\s+\S+\s+(UND|ABS|\d+)\s+(\S+)", line)
        if m and m.group(1) == "UND":
            imports.append(m.group(2).split("@")[0])
    info["imports"] = sorted(set(imports))[:80]

    strings_out = run(["strings", "-n", "5", "-tx", str(path)])
    kws = []
    for line in strings_out.splitlines():
        low = line.lower()
        if any(k in low for k in KEYWORDS):
            kws.append(line.strip()[:160])
    info["keyword_strings"] = kws[:60]

    sec = section_bytes(path, ".text")
    if sec:
        off, size = sec
        data = path.read_bytes()[off:off + min(size, 2_000_000)]
        info["text_entropy"] = round(entropy(data), 2)
        info["test_section"] = {"offset": hex(off), "size": size}
    return info


def main() -> int:
    ap = argparse.ArgumentParser(description="Binary triage (readelf/objdump/nm/strings)")
    ap.add_argument("binary")
    ap.add_argument("--json", action="store_true", help="output JSON")
    a = ap.parse_args()
    p = Path(a.binary)
    if not p.is_file():
        sys.exit(f"not a file: {p}")
    if not shutil.which("readelf"):
        sys.exit("readelf not found — install binutils")
    info = triage(p)
    if a.json:
        print(json.dumps(info, indent=2))
        return 0
    print(f"file    : {info['file']}")
    print(f"size    : {info['size']} bytes")
    print(f"class   : {info.get('class')} | type: {info.get('type')} | machine: {info.get('machine')}")
    print(f"entry   : {info.get('entry')}")
    print(f"nx={info['nx']} pie={info['pie']} canary={info['canary']} relro={info['relro']} "
          f"bind_now={info['bind_now']} stripped={info['stripped']}")
    if info.get("text_entropy") is not None:
        print(f".text entropy: {info['text_entropy']} ( >7 = packed/encrypted )")
    print(f"imports ({len(info['imports'])}): " + ", ".join(info["imports"][:25]))
    print(f"keyword strings ({len(info['keyword_strings'])}):")
    for s in info["keyword_strings"][:25]:
        print("  " + s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
