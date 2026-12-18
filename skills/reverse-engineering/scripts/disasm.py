#!/usr/bin/env python3
"""Disassembly helper around objdump/readelf (binutils, stdlib only).

Usage:
  disasm.py BIN --functions                 list function symbols
  disasm.py BIN --func main                 disassemble one function
  disasm.py BIN --start 0x1140 --stop 0x1200
  disasm.py BIN --xref "Correct"            find code referencing that string
  disasm.py BIN --hex 48c7c0deadbeef        search raw byte pattern in file
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path


def run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.stdout + p.stderr


def read_sections(path: Path) -> list[tuple[str, int, int, int]]:
    """(name, addr, offset, size) for alloc sections from readelf -SW."""
    out = run(["readelf", "-SW", str(path)])
    secs = []
    for line in out.splitlines():
        m = re.match(
            r"\s*\[\s*\d+\]\s+(\S+)\s+\S+\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)",
            line,
        )
        if m:
            secs.append((m.group(1), int(m.group(2), 16), int(m.group(3), 16), int(m.group(4), 16)))
    return secs


def file_off_to_va(secs, off: int):
    for name, addr, soff, size in secs:
        if soff <= off < soff + size and addr:
            return addr + (off - soff)
    return None


def disasm_text(path: Path) -> str:
    return run(["objdump", "-d", "-M", "intel", "--no-show-raw-insn", str(path)])


def list_functions(path: Path) -> None:
    out = run(["objdump", "-d", str(path)])
    seen = []
    for line in out.splitlines():
        m = re.match(r"^([0-9a-fA-F]+) <(.+)>:$", line)
        if m and m.group(2) not in seen:
            seen.append(m.group(2))
            print(f"0x{m.group(1)}  {m.group(2)}")


def slice_func(path: Path, func: str) -> int:
    out = disasm_text(path)
    lines = out.splitlines()
    start = None
    for i, line in enumerate(lines):
        m = re.match(r"^([0-9a-fA-F]+) <(.+)>:$", line)
        if m and (m.group(2) == func or (func in m.group(2) and start is None)):
            start = i
            break
    if start is None:
        print(f"function {func!r} not found", file=sys.stderr)
        return 1
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if re.match(r"^[0-9a-fA-F]+ <.+>:$", lines[j]):
            end = j
            break
    print("\n".join(lines[start:end]).rstrip())
    return 0


def slice_range(path: Path, start: int, stop: int | None) -> int:
    out = disasm_text(path)
    for line in out.splitlines():
        m = re.match(r"^\s*([0-9a-fA-F]+):", line)
        if not m:
            continue
        addr = int(m.group(1), 16)
        if addr < start:
            continue
        if stop is not None and addr >= stop:
            break
        print(line)
    return 0


def xref(path: Path, needle: str, addr_override: str | None) -> int:
    data = path.read_bytes()
    if addr_override:
        va = int(addr_override, 16)
    else:
        idx = data.find(needle.encode())
        if idx < 0:
            print(f"string {needle!r} not found in file", file=sys.stderr)
            return 1
        secs = read_sections(path)
        va = file_off_to_va(secs, idx)
        print(f"string @file 0x{idx:x} -> VA {hex(va) if va else None}", file=sys.stderr)
        if va is None:
            return 1
    out = disasm_text(path)
    lines = out.splitlines()
    addr_re = re.compile(rf"\b(?:0x)?{va:x}\b", re.I)
    hits = 0
    for i, line in enumerate(lines):
        if addr_re.search(line):
            lo = max(0, i - 1)
            print("\n".join(lines[lo:i + 2]))
            print("---")
            hits += 1
    if not hits:
        print("no xref found (try searching lea rip-relative rip; use ghidra/r2 axt)", file=sys.stderr)
        return 1
    return 0


def hex_search(path: Path, pattern: str) -> int:
    try:
        pat = bytes.fromhex(pattern.replace(" ", ""))
    except ValueError:
        sys.exit("--hex needs hex bytes, e.g. 48c7c0")
    data = path.read_bytes()
    idx, n = 0, 0
    while True:
        i = data.find(pat, idx)
        if i < 0:
            break
        print(f"0x{i:x}")
        n += 1
        idx = i + 1
    if not n:
        print("not found", file=sys.stderr)
        return 1
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="objdump/readelf disassembly helper")
    ap.add_argument("binary")
    ap.add_argument("--functions", action="store_true", help="list functions")
    ap.add_argument("--func", help="disassemble a function by symbol name")
    ap.add_argument("--start", help="range start (hex, file-relative VA)")
    ap.add_argument("--stop", help="range stop (hex)")
    ap.add_argument("--xref", help="string referenced by code")
    ap.add_argument("--xref-addr", help="VA to find xrefs to (hex)")
    ap.add_argument("--hex", help="byte pattern search (hex)")
    a = ap.parse_args()
    p = Path(a.binary)
    if not p.is_file():
        sys.exit(f"not a file: {p}")
    if a.functions:
        list_functions(p)
        return 0
    if a.func:
        return slice_func(p, a.func)
    if a.start:
        return slice_range(p, int(a.start, 16), int(a.stop, 16) if a.stop else None)
    if a.xref or a.xref_addr:
        return xref(p, a.xref or "", a.xref_addr)
    if a.hex:
        return hex_search(p, a.hex)
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
