# disassembly-manga

Hermes Agent skills for reverse engineering & manga pipeline — binary disassembly/triage/angr,
plus the Piccoma scramble de-scrambler + free-points toolkit.

Repo: **disassembly-manga** (sebelumnya `reverse-engineering-skill`). Nama skill di Hermes
tetap `reverse-engineering` dan `piccoma-download`, jadi `skill_view(name='...')` nggak pecah.

## Isi

```
skills/
  software-development/reverse-engineering/
    SKILL.md                  # triage, disasm, xref, angr, pitfalls
    scripts/
      triage.py               # type, arch, protections (NX/PIE/canary/RELRO), imports, strings, entropy
      disasm.py               # list funcs, disasm func/range, xref string -> code, hex search
      angr_template.py        # template solver angr (stdin / argv1 / find-avoid)
    references/
      tool-cheatsheet.md      # objdump, readelf, nm, r2, ghidra headless, gdb, strace
      angr-recipes.md         # symbolic stdin/argv, veritesting, hooks, unicorn
      anti-analysis.md        # packing, anti-debug, patching, custom VM, PE/.NET
  media/piccoma-download/
    SKILL.md                  # pipeline Piccoma: fetch, de-scramble, translate, upload
    scripts/
      unscramble_pages.py     # CLI de-scramble + rebuild PDF/CBZ + metrik seam
      refetch_with_fresh_sig.py
      grab_next.py
      piccoma_register.py
      perm_batch.js           # permutasi seedrandom (butuh Node)
      vendor/seedrandom.js
    references/
      scrambled-pages.md      # LFSR Galois seed 37 tap 11 + anatomi URL CDN + trik re-sign
      page-structures.md
      points-and-campaigns.md
      free-points-kuji.md     # event 16442, aturan tiket WF, endpoint
install.sh                    # copy semua skill ke ~/.hermes/skills/<kategori>/
```

### `reverse-engineering` — disassembly umum

Triage ELF/PE/Mach-O, disasm satu fungsi, xref string, hex search, template solver angr.
Helper-nya stdlib Python di atas binutils; radare2/Ghidra/gdb/angr opsional.

### `piccoma-download` — disassembly manga (Piccoma)

- Scramble halaman: XOR byte dengan Galois LFSR (seed 37, tap 11); seed = turunan checksum
  segmen URL gambar + digit-sum `expires`; permutasi tile = `seedrandom.shuffle`.
- `unscramble_pages.py` — de-scramble folder/URL, lapor metrik seam, rebuild PDF+CBZ.
- URL CDN `pcm.kakaocdn.net/dna/<x>/<y>/<cs>/iNNNNN.jpg?credential=..&expires=..&signature=..`
  — `<cs>` diabaikan CDN, signature tidak terikat path, `expires` 24 jam → `refetch_with_fresh_sig.py`.
- Kuji gratis (`free-points-kuji.md`), klaim WF (`POST /web/user/access`), struktur halaman.

## Install

```bash
git clone https://github.com/Arybil/disassembly-manga.git
cd disassembly-manga
bash install.sh            # -> ~/.hermes/skills/software-development/reverse-engineering
                          #    ~/.hermes/skills/media/piccoma-download
```

```python
skill_view(name='reverse-engineering')
skill_view(name='piccoma-download')
```

Manual: copy folder `skills/<kategori>/<nama>/` ke `~/.hermes/skills/<kategori>/<nama>/`.

## Contoh

```bash
# disassembly
python3 skills/software-development/reverse-engineering/scripts/triage.py ./chal
python3 skills/software-development/reverse-engineering/scripts/disasm.py ./chal --functions
python3 skills/software-development/reverse-engineering/scripts/disasm.py ./chal --func main
python3 skills/software-development/reverse-engineering/scripts/disasm.py ./chal --xref "Correct"
python3 skills/software-development/reverse-engineering/scripts/disasm.py ./chal --hex 48c7c0
~/.venvs/angr/bin/python skills/software-development/reverse-engineering/scripts/angr_template.py \
    ./chal --stdin --len 32 --find Correct --avoid Wrong

# manga: de-scramble halaman Piccoma
python3 skills/media/piccoma-download/scripts/unscramble_pages.py --dir ~/piccoma/220505/ep07
python3 skills/media/piccoma-download/scripts/unscramble_pages.py --urls urls.json --seed <SEED>
```

## Dependensi

- Wajib: `binutils` (objdump, readelf, nm, strings), `file`, Python 3.9+
- Node.js hanya untuk `perm_batch.js` (permutasi seedrandom)
- Opsional: `gdb`, `radare2`/`rizin`, Ghidra, `strace`/`ltrace`, `upx`, `angr` (venv terpisah)
- Piccoma: akses situs butuh proxy JP (region-locked)

## License

MIT
