#!/usr/bin/env python3
"""angr solver template — find input reaching success, avoiding failure.

Requires: pip install angr   (large: z3 + pyvex + unicorn; use a venv)

Usage:
  angr_template.py BIN --find "Correct" --avoid "Wrong" --stdin --len 32
  angr_template.py BIN --find "Correct" --avoid "Wrong" --argv1 --len 24
  angr_template.py BIN --find-addr 0x401234 --avoid-addr 0x401250 --stdin --len 16
"""
from __future__ import annotations

import argparse
import sys


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("binary")
    ap.add_argument("--find", default="Correct", help="stdout substring = success")
    ap.add_argument("--avoid", default="Wrong", help="stdout substring = failure")
    ap.add_argument("--find-addr", help="success address (hex); overrides --find")
    ap.add_argument("--avoid-addr", help="failure address (hex); overrides --avoid")
    ap.add_argument("--stdin", action="store_true", help="input read from stdin")
    ap.add_argument("--argv1", action="store_true", help="input is argv[1]")
    ap.add_argument("--len", type=int, default=32, help="symbolic input length in bytes")
    ap.add_argument("--veritesting", action="store_true", help="enable veritesting")
    a = ap.parse_args()

    try:
        import angr
    except ImportError:
        sys.exit("angr not installed: python3 -m pip install angr (use a venv)")
    try:
        import claripy
    except ImportError:  # angr >= 10 vendors claripy as angr.claripy
        claripy = getattr(angr, "claripy", None)
        if claripy is None:
            sys.exit("claripy not found — install angr in a clean venv")

    proj = angr.Project(a.binary, auto_load_libs=False)
    buf = None

    if a.stdin:
        buf = claripy.BVS("stdin_in", a.len * 8)
        state = proj.factory.entry_state(stdin=angr.SimFileStream(name="stdin", content=buf))
    elif a.argv1:
        buf = claripy.BVS("argv1_in", a.len * 8)
        state = proj.factory.entry_state(args=[a.binary, buf])
    else:
        state = proj.factory.entry_state()

    if buf is not None:
        for i in range(a.len):
            c = buf.get_byte(i)
            state.solver.add(c >= 0x20, c <= 0x7E)

    simgr = proj.factory.simulation_manager(state)
    if a.veritesting:
        simgr.use_technique(angr.exploration_techniques.Veritesting())

    def _find(st):
        if a.find_addr:
            return st.addr == int(a.find_addr, 16)
        return a.find.encode() in st.posix.dumps(1)

    def _avoid(st):
        if a.avoid_addr:
            return st.addr == int(a.avoid_addr, 16)
        return a.avoid.encode() in st.posix.dumps(1)

    simgr.explore(find=_find, avoid=_avoid)

    if simgr.found:
        st = simgr.found[0]
        if buf is not None:
            data = st.solver.eval(buf, cast_to=bytes)
            print("INPUT:", data.decode("latin1"))
        else:
            print("FOUND at", hex(st.addr))
        return 0
    print("no solution (try --veritesting, another --len, or --find-addr/--avoid-addr)")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
