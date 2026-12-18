# disassembly-manga

Hermes Agent skill for reverse engineering & disassembly — triage, static analysis, disasm
helper, angr template — plus stdlib Python helpers around binutils.

Repo ini **disassembly-manga**. Nama skill di Hermes tetap `reverse-engineering`
(id registry: `skill_view(name='reverse-engineering')`), jadi install lama tidak pecah.

## Isi

```
skills/reverse-engineering/
  SKILL.md                  # skill Hermes (trigger, procedure, pitfalls, verification)
  scripts/
    triage.py               # type, arch, protections (NX/PIE/canary/RELRO), imports, strings, entropy
    disasm.py               # list funcs, disasm func/range, xref string -> code, hex search
    angr_template.py        # template solver angr (stdin / argv1 / find-avoid)
  references/
    tool-cheatsheet.md      # objdump, readelf, nm, r2, ghidra headless, gdb, strace
    angr-recipes.md         # symbolic stdin/argv, veritesting, hooks, unicorn
    anti-analysis.md        # packing, anti-debug, patching, custom VM, PE/.NET
install.sh                  # copy skill ke ~/.hermes/skills
```

## Install

```bash
git clone https://github.com/Arybil/disassembly-manga.git
cd disassembly-manga
bash install.sh            # -> ~/.hermes/skills/software-development/reverse-engineering
```

Lalu load skill di Hermes:

```python
skill_view(name='reverse-engineering')
```

## Dependensi

- Wajib: `binutils` (objdump, readelf, nm, strings), `file`
- Opsional: `gdb`, `radare2`/`rizin`, Ghidra, `strace`/`ltrace`, `upx`
- Python: `angr` untuk constraint solving (venv terpisah, berat)

## Contoh

```bash
python3 skills/reverse-engineering/scripts/triage.py ./chal
python3 skills/reverse-engineering/scripts/disasm.py ./chal --functions
python3 skills/reverse-engineering/scripts/disasm.py ./chal --func main
python3 skills/reverse-engineering/scripts/disasm.py ./chal --start 0x1140 --stop 0x1200
python3 skills/reverse-engineering/scripts/disasm.py ./chal --xref "Correct"
python3 skills/reverse-engineering/scripts/disasm.py ./chal --hex 48c7c0
~/.venvs/angr/bin/python skills/reverse-engineering/scripts/angr_template.py ./chal \
    --stdin --len 32 --find Correct --avoid Wrong
```

## License

MIT
