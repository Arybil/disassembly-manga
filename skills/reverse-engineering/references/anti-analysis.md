# Anti-analysis: packing, anti-debug, patching, custom VMs

## Packed / obfuscated

Detect: `.text` entropy > 7.0, `upx` magic `UPX!`, tiny imports, section names like `UPX0/UPX1`.

```bash
# UPX
upx -d bin -o bin.unpacked

# Generic: dump at OEP with gdb/unicorn; find OEP via stack after unpacker
# (break at __libc_start_main / VirtualProtect / mprotect return)
```

Single-byte XOR strings: scan file for strings and try xor with every byte, look for "flag"/"Correct".

```python
data = open("bin","rb").read()
for k in range(256):
    t = bytes(b ^ k for b in data)
    if b"Correct" in t: print(k)
```

Base64/rot13/hex in `.rodata` is common — decode candidates before concluding "no strings".

## Anti-debug

- `ptrace(PTRACE_TRACEME)` in main → returns nonzero under debugger → branch to fail/exit.
  Patch: force return 0, or `b *` after ptrace call and `set $rax=0`, or `r2: wa nop` over the test.
- `int3` scanning, `/proc/self/status` TracerPid check, timing checks.
- Run Linux samples in a throwaway container: `docker run --rm -it -v $PWD:/w work`.
- Dynamic libs: `LD_PRELOAD` a stub for `ptrace` that returns 0.

## Patching

```
# radare2
r2 -w bin
wa nop @ 0x1145            # nop one instruction
wa jmp 0x1180 @ 0x1145     # retarget branch
wx 9090 @ 0x1145           # write bytes
```

Python byte patch (offset = file offset of the instruction, from objdump VA via section map):

```python
data = bytearray(open("bin","rb").read())
data[0x1145:0x1149] = b"\x90\x90\x90\x90"
open("bin.patched","wb").write(data)
```

Verify: rerun → the previously failing branch now succeeds; note that a patched binary is a
local proof, not the answer if the task wants the input.

## Custom VM / bytecode

- Pattern: a `switch` on opcode bytes, an instruction array in `.rodata`/`.data`, a small
  interpreter loop. Identify the dispatch (`movzx eax, byte ptr [rdi]` → jump table).
- Reimplement the VM in Python from the disasm; dump the bytecode array; run it.
- Or use angr on the VM loop with symbolic input (works when state space small).

## PE / Mach-O quick notes

- PE: `objdump -p` for imports/sections, `strings -e l` for wide strings.
- .NET: `ilspycmd` / `dnSpy`; Java: `jadx` / `cfr`.
- Mach-O: `otool -L`, `nm -m`.
