# disassembly-manga

Satu skill Hermes Agent untuk dua pekerjaan:

1. **Reverse engineering & disassembly** — triage ELF/PE/Mach-O, disasm fungsi, xref string,
   hex search, solver angr.
2. **Piccoma manga** — ambil data & chapter, de-scramble tile 50 px (LFSR + seedrandom),
   klaim chapter gratis, PDF/CBZ, lanjut translate/upload.

Dulu dua skill terpisah (`reverse-engineering` di software-development dan `piccoma-download` di
media) — sekarang **di-merge jadi satu**: `skills/media/disassembly-manga/`.

## Isi

```
skills/media/disassembly-manga/
  SKILL.md                    # Part 1: reverse engineering · Part 2: Piccoma pipeline
  scripts/
    triage.py                 # type, arch, protections (NX/PIE/canary/RELRO), imports, strings, entropy
    disasm.py                 # list funcs, disasm func/range, xref string -> code, hex search
    angr_template.py          # template solver angr (stdin / argv1 / find-avoid)
    unscramble_pages.py       # CLI de-scramble 50px tiles + rebuild PDF/CBZ + metrik seam
    refetch_with_fresh_sig.py # re-sign path list pakai query segar (expires 24 jam)
    grab_next.py              # grabber multi-akun (cookie jar ~/piccoma/accounts/*.txt)
    piccoma_register.py       # daftar akun Piccoma lewat proxy JP
    perm_batch.js             # permutasi seedrandom (butuh Node)
    vendor/seedrandom.js
  references/
    tool-cheatsheet.md        # objdump, readelf, nm, r2, ghidra headless, gdb, strace
    angr-recipes.md           # symbolic stdin/argv, veritesting, hooks, unicorn
    anti-analysis.md          # packing, anti-debug, patching, custom VM, PE/.NET
    scrambled-pages.md        # LFSR Galois seed 37 tap 11, seed derivation, anatomi URL CDN, re-sign
    page-structures.md        # struktur HTML product/episode list
    points-and-campaigns.md   # endpoint poin, kupon, kuji, freeplus
    free-points-kuji.md       # event 16442, aturan tiket WF, download WF
install.sh                    # copy semua skill ke ~/.hermes/skills/<kategori>/
```

### Part 1 — reverse engineering

Triage, disasm satu fungsi, xref string, hex search, template solver angr. Helper stdlib Python
di atas binutils; radare2/Ghidra/gdb/angr opsional.
Bagian "Cross-over" merangkum teknik dari kasus Piccoma yang kepakai di RE umum: WASM
(wasm2wat/wasm-decompile), PRNG+permutasi (seedrandom), rantai seed (checksum→rotate→LFSR),
verifikasi pakai metrik (seam), dan tamper matrix.

### Part 2 — Piccoma de-scramble

- Scramble halaman: XOR byte dengan Galois LFSR (seed 37, tap 11); seed = turunan checksum
  segmen URL gambar + digit-sum `expires`; permutasi tile = `seedrandom.shuffle`.
- URL CDN `pcm.kakaocdn.net/dna/<x>/<y>/<cs>/iNNNNN.jpg?credential=..&expires=..&signature=..`
  — `<cs>` diabaikan CDN, signature tidak terikat path, `expires` 24 jam → `refetch_with_fresh_sig.py`.
- Kuji gratis, klaim WF (`POST /web/user/access`), status lock (free / waitfree / point).

## Install

```bash
git clone https://github.com/Arybil/disassembly-manga.git
cd disassembly-manga
bash install.sh            # -> ~/.hermes/skills/media/disassembly-manga
```

```python
skill_view(name='disassembly-manga')
```

Manual: copy `skills/media/disassembly-manga/` ke `~/.hermes/skills/media/disassembly-manga/`.

## Contoh

```bash
S=skills/media/disassembly-manga/scripts

# disassembly
python3 $S/triage.py ./chal
python3 $S/disasm.py ./chal --functions
python3 $S/disasm.py ./chal --func main
python3 $S/disasm.py ./chal --xref "Correct"
python3 $S/disasm.py ./chal --hex 48c7c0
~/.venvs/angr/bin/python $S/angr_template.py ./chal --stdin --len 32 --find Correct --avoid Wrong

# manga: de-scramble halaman Piccoma
python3 $S/unscramble_pages.py --dir ~/piccoma/220505/ep07
python3 $S/unscramble_pages.py --urls urls.json --seed <SEED> --rebuild --seam
```

## Dependensi

- Wajib: `binutils` (objdump, readelf, nm, strings), `file`, Python 3.9+
- Node.js hanya untuk `perm_batch.js` (permutasi seedrandom)
- Opsional: `gdb`, `radare2`/`rizin`, Ghidra, `strace`/`ltrace`, `upx`, `angr` (venv terpisah)
- Piccoma: akses situs butuh proxy JP (region-locked)

## License

MIT
