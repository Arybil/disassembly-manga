# Tool cheatsheet

## Triage (binutils)

```bash
file -b bin
readelf -hW bin            # class, type (DYN=PIE), machine, entry
readelf -lW bin            # GNU_STACK RWE => no NX; GNU_RELRO => partial RELRO
readelf -dW bin            # BIND_NOW / FLAGS_1 NOW => full RELRO
readelf -SW bin            # section addr/offset/size — map file offset <-> VA
readelf --dyn-syms -W bin | grep UND    # imports
nm -an bin | head; nm -D bin
strings -n 5 -tx bin | grep -iE 'flag|pass|secret|correct|wrong'
```

## Disassemble

```bash
objdump -d -M intel bin                      # all
objdump -d -M intel --start-address=0x1140 --stop-address=0x1200 bin
objdump -d -M intel bin | sed -n '/<main>:/,/^$/p'
objdump -d -M intel bin | grep -n '2004'     # xref to VA 0x2004
objdump -s -j .rodata bin                    # dump data
objdump -R bin                               # GOT relocations
readelf -rW bin                              # relocs
```

## radare2 / rizin

```
aaa                     analyze all
afl                     list functions
pdf @ main              disassemble function
axt @ 0x2004            xrefs to address
axt @@ str.Correct      xrefs to string
/ flag                  search string
/x 48c7c0deadbeef       search bytes
wa nop @ 0x1145         patch
wx 90 90 @ 0x1145       write bytes
pdg                     ghidra decompiler (r2ghidra plugin)
e asm.syntax=intel
```

## Ghidra headless (decompile to C)

```
$GHIDRA_HOME/support/analyzeHeadless /tmp/ghproj proj1 \
  -import bin -analysisTimeoutPerFile 120 \
  -postScript Decompile.py main > out.c
```

`Decompile.py` (script in ghidra_scripts): use `DecompInterface()` on a function and
`decompileFunction(f, 60, monitor)`; print `getDecompiledFunction().getC()`.

## gdb

```
gdb -q ./bin
b *main                 # or b *0x1140
r < input.txt           # run with stdin
x/10i $pc               # disasm around pc
x/s $rdi                # string arg
p/x $rax
info proc mappings      # load base (PIE)
vmmap                   # pwndbg
checksec                # pwndbg / gef
```

## Dynamic / tracing

```bash
strace -f -e trace=file,read,write ./bin
ltrace ./bin                       # library calls (needs install)
strace -f -c ./bin                 # syscall summary
```

## checksec one-liner (no pwntools needed)

```bash
readelf -hW bin | grep Type
readelf -lW bin | grep GNU_STACK
readelf -dW bin | grep -E 'BIND_NOW|FLAGS'
nm -an bin | grep -c __stack_chk_fail
```
