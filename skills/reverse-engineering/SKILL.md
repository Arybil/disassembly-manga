---
name: reverse-engineering
description: "Disassemble and reverse binaries: triage, static, dynamic."
version: 0.1.0
author: Arybil (Arybil), Hermes Agent
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [reverse-engineering, disassembly, binary, objdump, ghidra, radare2, angr, gdb]
    related_skills: [systematic-debugging]
---

# Reverse Engineering & Disassembly

Repo: https://github.com/Arybil/disassembly-manga (skill id tetap `reverse-engineering`).

Analyze compiled binaries (ELF/PE/Mach-O): fast triage, disassemble a function, find string
xrefs, trace at runtime, and solve input checks with angr. Helpers are stdlib Python around
binutils; radare2/Ghidra/gdb/angr are optional power tools (see `references/`).

## When to Use

- User hands a binary/crackme/challenge: "apa ini", "cari flag/password", "bypass check ini".
- Need disassembly of one function, xrefs to a string, or a byte patch.
- License/input validation, checksum puzzles, custom VM / bytecode.
- Malware-ish sample that must be understood before running.
- Don't use for: source-level debugging (use `systematic-debugging`, `python-debugpy`); web/API pentest.

## Prerequisites

- binutils: `objdump`, `readelf`, `nm`, `strings` (Linux default; `apt-get install binutils`).
- Optional: `gdb` (+ pwndbg), `radare2`/`rizin`, Ghidra (headless), `strace`/`ltrace`,
  Python `angr` + `capstone`.
- Check: `terminal(command=\"command -v objdump readelf nm strings file\")`.

## How to Run

Use `terminal` to call the helpers (paths relative to this skill dir):

```bash
# 1) triage: type, arch, protections, imports, keyword strings, entropy
python3 scripts/triage.py ./chal [--json]

# 2) list functions / disassemble one / range
python3 scripts/disasm.py ./chal --functions
python3 scripts/disasm.py ./chal --func main
python3 scripts/disasm.py ./chal --start 0x1140 --stop 0x1200

# 3) who references a string? (string -> file offset -> VA -> xref in .text)
python3 scripts/disasm.py ./chal --xref "Correct"

# 4) angr solver (input on stdin / argv)
python3 scripts/angr_template.py ./chal --find "Correct" --avoid "Wrong" --stdin --len 32
```

## Quick Reference

```bash
file chal; readelf -hW chal | head -20
readelf -lW chal | grep GNU_STACK          # RWE = no NX
readelf -dW chal | grep -E 'BIND_NOW|FLAGS' # RELRO / PIE hints
nm -n chal | head -30; nm -D chal          # symbols / imports
objdump -d -M intel chal                   # disassemble all
strings -n 5 -tx chal | grep -iE 'flag|pass|secret|correct|wrong|key'
objdump -d -M intel chal | grep -n "2004"   # xref hex address (see references)
strace -f ./chal; ltrace ./chal
gdb -q ./chal -ex 'b *main' -ex run -ex 'x/10i $pc' -ex quit
```

More in `references/tool-cheatsheet.md` (radare2, Ghidra headless, gdb, checksec),
`references/angr-recipes.md` (find/avoid, argv, veritesting, hooks), and
`references/anti-analysis.md` (patching, packing, anti-debug, custom VM).

## Procedure

1. **Triage** — `triage.py`: record class/arch/entry, protections (NX/PIE/canary/RELRO), imports,
   interesting strings. Done when you can name the checking flow's likely function.
2. **Locate the check** — pick a success/fail string (`strings -tx`), run `disasm.py --xref` to
   find the comparing code. Done when you have the function + compare instruction.
3. **Static read** — `disasm.py --func <sym>` (or Ghidra decompiler). Annotate inputs, constants,
   loops. Done when the input→output transform is written in plain words.
4. **Dynamic confirm** — `strace`/`ltrace`, or a gdb breakpoint at the compare with args
   (`x/s $rsi` etc.). Done when you see real compared bytes for a known input.
5. **Solve or patch** — invert the transform in Python, or angr for constraint cases. Patch
   variant: change the branch (r2 `wa jmp ...`) or NOP the compare.
6. **Verify + report** — rerun the binary with the recovered input: success path; for a patch,
   show the byte diff and the new behaviour. Record hash + addresses in the write-up.

## Pitfalls

- **PIE**: objdump addresses are file-relative offsets. Runtime address = offset + load base
  (`gdb: info proc mappings`). Pass file offsets to `--start/--stop`.
- **Stripped**: no `main`. In `_start`, `rdi` is passed to `__libc_start_main` → that is main.
- **`strings -tx` offset ≠ virtual address.** Map file offset to VA with section headers
  (`readelf -SW`, `.rodata`: Offset vs Addr) or just let `disasm.py --xref` do it.
- **Packing**: `.text` entropy > 7 or UPX header → unpack first (`references/anti-analysis.md`).
- **UTF-16 / stack strings / XOR** — `strings -e l`, and run single-byte XOR scan if strings look garbage.
- **Anti-debug** — check `ptrace`; patch the branch or run in a container/VM. Untrusted binaries:
  never on the host; use a disposable sandbox.
- **angr state explosion** — `veritesting=True`, hook expensive functions, constrain input to
  printable, prefer `find=<addr>` over a string match.

## Verification

- Recovered input runs the binary to the success path (paste the output).
- Patch: bytes before/after + behaviour change (e.g. "Wrong" → "Correct").
- Every claim (function name, address, protection) cites triage/disasm output, never memory.
