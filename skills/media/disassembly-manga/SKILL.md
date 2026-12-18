---
name: disassembly-manga
description: "Use when disassembling binaries (triage, disasm, angr) or pulling, de-scrambling and translating Piccoma manga."
version: 1.0.0
author: Arybil (Arybil), Hermes Agent
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [reverse-engineering, disassembly, binary, objdump, ghidra, radare2, angr, gdb, manga, piccoma, scramble, downloads, geo-block]
    related_skills: [systematic-debugging, blocked-page-recovery, manga-auto-translate, pdf, softkomik-ai-translate]
---

# Disassembly Manga

Repo: https://github.com/Arybil/disassembly-manga (skill id `disassembly-manga`).

One skill, two jobs:

1. **Reverse engineering & disassembly** — triage ELF/PE/Mach-O, disassemble a function, xref a
   string, solve input checks with angr (below, part 1).
2. **Piccoma manga pipeline** — fetch product/episode data, unlock free chapters, **de-scramble
   the 50 px tile scramble** (LFSR + seedrandom), package PDF/CBZ, then translate/upload
   (below, part 2).

Scripts from both parts live in this skill's `scripts/`; references in `references/`.

## Part 1 — Reverse engineering & disassembly (general)

Analyze compiled binaries (ELF/PE/Mach-O): fast triage, disassemble a function, find string
xrefs, trace at runtime, and solve input checks with angr. Helpers are stdlib Python around
binutils; radare2/Ghidra/gdb/angr are optional power tools (see `references/`).

### When to Use

- User hands a binary/crackme/challenge: "apa ini", "cari flag/password", "bypass check ini".
- Need disassembly of one function, xrefs to a string, or a byte patch.
- License/input validation, checksum puzzles, custom VM / bytecode.
- Malware-ish sample that must be understood before running.
- Don't use for: source-level debugging (use `systematic-debugging`, `python-debugpy`); web/API pentest.

### Prerequisites

- binutils: `objdump`, `readelf`, `nm`, `strings` (Linux default; `apt-get install binutils`).
- Optional: `gdb` (+ pwndbg), `radare2`/`rizin`, Ghidra (headless), `strace`/`ltrace`,
  Python `angr` + `capstone`, `wabt` (`wasm2wat`, `wasm-decompile`) for WASM.
- Check: `terminal(command=\"command -v objdump readelf nm strings file\")`.

### How to Run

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

### Quick Reference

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

### Procedure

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

### Pitfalls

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

### Verification

- Recovered input runs the binary to the success path (paste the output).
- Patch: bytes before/after + behaviour change (e.g. "Wrong" → "Correct").
- Every claim (function name, address, protection) cites triage/disasm output, never memory.

### Cross-over: what the Piccoma case (Part 2) adds to the RE toolbox

Part 2 is a worked reverse-engineering case; these techniques transfer to any binary/web target:

- **WASM**: `wasm2wat` / `wasm-decompile` (`wabt`) read a wasm module; check env/branch conditions
  before trusting a result (Part 2's `dd` has two parameter sets, JP vs local mirror — the wrong
  one still "works", just yields a wrong answer).
- **Custom PRNG / permutation**: recover the seed from data, reimplement the generator exactly
  (`seedrandom@3.0.5` Fisher–Yates) rather than reimplementing "something similar".
- **Seed derivation chain**: checksum from URL → rotate by digit-sum → LFSR XOR (`dd`) → seed.
  Write the chain down step by step; never skip an intermediate transform.
- **Metric-based verification**: define a numeric score (Part 2's seam metric, ~70 → ~6) instead of
  eyeballing output — it proves both the decode and the failure.
- **Tamper matrix**: to prove what is client-side vs server-side, probe one variable at a time and
  record the status code (`expires` bumped → 404, `cs` swapped → 206, path guessed → 404).

---

## Part 2 — Piccoma: download, de-scramble, points, accounts

Extract everything about a Piccoma (ピッコマ) title: product metadata, the full episode list
with real prices, and the page images of every **free** episode — then hand it back as files
plus a numbers-first report.

### When to Use

- The user drops a `piccoma.com/web/product/<PID>` link, or names a Piccoma work and wants its
  chapters.
- A "tarik semua / download all" request on a Japanese manga platform where chapters are
  point-gated (free / wait-free / paid) rather than behind one paywall.
- A page renders as a Japanese "Japan only" notice — the fix is a JP proxy, and this skill carries
  the exact route (`blocked-page-recovery` has the generic harness).

Not for: Korean/other webtoon hosts, or translating the pages after download
(`manga-auto-translate`).

### Hard constraint first: the site is Japan-only

`piccoma.com` returns `200` with a stub to any non-Japanese IP: "本ページは日本国内でのみ閲覧いただけ
ます / this service can only be used from Japan". Title tag is the generic site title, body ~7 KB.
Do not report that as "page is empty" — it is a geo-fence.

```bash
# discovery + probe a JP proxy (see blocked-page-recovery for the harness)
python3 $HOME/.hermes/skills/web/blocked-page-recovery/scripts/find_working_proxy.py \
  "https://piccoma.com/web/product/<PID>" --country JP --absent "国内でのみ"
```

The user is in Indonesia and **cannot open, register or read the site at all** — never ask them to
open a viewer, buy a chapter or hand over a cookie jar; every HTML step runs through the JP proxy with an
agent-created account, and only the final files go back to them.

Route only the HTML through the proxy. The image CDN `pcm.kakaocdn.net` is **not** geo-fenced —
fetch it directly with `curl`, ~10x faster than a free proxy. Signs you are still on the
stub: no `og:title` with a Japanese work name, no `data-episode_id` anywhere in the body.

### Procedure

1. **Product page** `https://piccoma.com/web/product/<PID>` via the JP proxy → save HTML.
   Everything needed for the report is in it: `og:title/og:image/og:description`,
   two JSON-LD blocks (`BreadCrumbList` gives author/genre/publisher links, `Product` gives
   name/genre/lowprice), the tag row, the like count, and the related-work carousels
   (同じ作家の作品 / この作品を読んだあなたへ / 同じ掲載誌の作品).
2. **Episode list** `https://piccoma.com/web/product/<PID>/episodes` → parse per `<li>` block.
   Each block carries `data-episode_id`, an `<h2>` title, and a status `<div>` whose class is
   the price: `PCM-epList_status_free` = `¥0`, `PCM-epList_status_waitfree` = 待てば¥0
   (free after the wait timer, needs login), `PCM-epList_status_point` with `<p class="js_point">55</p>`
   = paid in points. Exact patterns: `references/page-structures.md`.
3. **Free episode pages** `https://piccoma.com/web/viewer/<PID>/<EPISODE_ID>` — the viewer HTML of a
   free episode embeds the full signed page list:
   `//pcm.kakaocdn.net/dna/<x>/<y>/<z>/i00001.jpg?credential=…&expires=…&signature=…`.
   Sort by the `iNNNNN` index and download **directly** (no proxy). A locked episode answers
   `302` with an empty body — that is the login gate, not an error.
4. **Download in parallel with one curl config**, never a shell loop:

```bash
# cfg = repeating  url = "https:…"  /  output = "/abs/path/01.jpg"  pairs
curl -K /tmp/dl.cfg --parallel --parallel-max 8 -sS -A "Mozilla/5.0" \
     -w "%{http_code} %{size_download}\n"
```

5. **Check `_pdata_.isScrambled` before packaging.** When it is `true` the CDN JPEG is a
   tile-scramble, not a page: packaged straight into a PDF it reads as a mosaic with sliced text
   (this is what "gambarnya hancur" looks like — the files are fine, the order is not). Unscramble
   first — algorithm, seed derivation and a local viewer harness in `references/scrambled-pages.md`.
6. **Package for reading**: PIL → one PDF + one CBZ per episode. The CDN JPEGs are frequently
   truncated (missing EOI tail) and PIL raises `image file is truncated`; set
   `ImageFile.LOAD_TRUNCATED_IMAGES = True` before opening. Verify the PDF page count equals the
   image count before telling the user it is done.
7. **Deliver** into `~/piccoma/<PID>/`: `cover.png`, `epNN/` raw JPGs, `epNN.pdf`, `epNN.cbz`,
   `<PID>.json` (all metadata + episode table + file manifest), `README.txt` (plain summary).

### Account, login, and the four lock states

A Piccoma web account is free and unlocks the 待てば (wait-free) chapters. Whole flow over curl
through a JP proxy, cookie jar in `-c/-b`: 

1. `GET /web/acc/register` → POST the hidden `csrfmiddlewaretoken` + `email` + `next_url=/web/` to
   `/web/acc/email/register?registration=Y`. It answers with "認証メールを送信しました" (NO form yet).
2. Read the verification mail (Gmail connector: `from:piccoma`), open
   `/web/acc/email/signature/<hash>` → that page carries `_userData_.signature` and a
   csrf token, and serves the password/nickname form.
3. Finish with a JSON POST (form-encoded works) to `/web/acc/profile/register_result` sending
   `signature`, `password` (8–16 chars, alnum + listed symbols), `nickname`; empty
   `birthday/gender/genre` are accepted. `{"status": 0}` = account live, session cookie set.
4. Login later: `GET /web/acc/email/signin` → POST `email`+`password` to the same path → 302 `/web/`.
   Confirm with `GET /web/acc/profile` → `is_authenticated: 'Y'` and the nickname.

Lock states on the episode list once logged in (same class names as the anon page):

- `PCM-epList_status_free` — ¥0, readable with no account.
- `PCM-epList_status_waitfreeRead` — free ticket already granted, shows 閲覧期限 残り NN時間
  (a read deadline, e.g. 71 h). Read it NOW via `/web/viewer/s/<PID>/<EP>`, which returns the page list.
- `PCM-epList_status_waitfree` — 待てば¥0, the wait timer has not elapsed. `/web/viewer/s/...`
  answers `302 → /web/product/<PID>` logged out, or `200` with **no** `pcm.kakaocdn.net` URLs once a
  session cookie is present. Judge readability by the presence of page URLs, never by status code.
  Roughly one chapter per ~23 h per account; nothing to bypass.
- `PCM-epList_status_point` — paid, shows `<p class="js_point">55</p>` plus a `5` (preview pages).
  The viewer 302s and yields no page URLs, but the **images are not access-controlled**: the CDN
  validates only the query triple, never the path, so a paid episode becomes permanently
  re-downloadable the moment its path list is observed once (a purchase, a 待てば read, a leaked URL).
  Re-sign a known path list with a fresh query lifted from any free episode via
  `scripts/refetch_with_fresh_sig.py`. The only unknown is the per-page random `<X>/<Y>`, which cannot
  be derived — see `references/scrambled-pages.md` → "CDN URL anatomy". Free-credit routes (daily kuji,
  coupons, gift codes, offerwall) and the frontend's full endpoint map: `references/points-and-campaigns.md`.

`/web/viewer/<PID>/<EP>` always 302s to `/web/viewer/s/<PID>/<EP>`; go straight to the `/s/` URL
and follow redirects with `-L`, then check whether the body still carries `pcm.kakaocdn.net` URLs.

For "keep grabbing as chapters unlock", a cron job every 6 h running a script that skips episodes
whose `epNN/` already has JPEGs and re-tests `/web/viewer/s/...` is enough; the `pksid` cookie lasts
~7 days, after which the script must log in again with email+password. Ready-made multi-account
grabber: `scripts/grab_next.py` (copy to `~/.hermes/scripts/` for the cron runner, which only accepts
paths relative to that dir).

#### One account = one instant wait-free ticket

A freshly registered account can read the chapter that was 待てば for the previous account
**immediately** (`PCM-epList_status_waitfreeRead` with a ~71 h 閲覧期限), so the cheapest way to pull
the wait-free block is one account per chapter instead of waiting ~23 h each. Keep every jar in
`~/piccoma/accounts/<name>.txt` and have the grabber try each jar per episode until one returns a
page list — that also survives one account's cookie expiring. Paid (`_status_point`) chapters are
the only ones an account cannot unlock.

#### Choosing the mailbox for the verification link

The registration is worthless until the `signature/<hash>` link is opened: the "認証メールを送信しました"
page is only a claim that mail was sent. Read the link from a mailbox you can actually query — the
Gmail connector works (`query="from:piccoma"`, then regex `https://piccoma\.com/web/acc/email/signature/[0-9a-f]+`
out of the body). Disposable inbox APIs (e.g. the Litensi mail endpoint used for other signups)
return `status: WAITING` with an empty `message`/`full_message` while nothing has landed, and their
receive window is only minutes — check the order's `expires_at` before you start, and re-trigger the
Piccoma email from a fresh `/web/acc/register` POST rather than assuming the old token still works.
The signature URL is valid 180 minutes and only the latest one per email is useful.

Default to a mailbox the **user** owns — do not buy an inbox unless they ask for it, and ask which
address before spending anything.

- Gmail connector: attach the address under an alias (`manage_connections` action=connect,
  connector gmail, `alias=<short name>`), then pass that address as `user_id` to `FETCH_EMAILS` — the
  default account's inbox does not show another account's mail. No purchase, no window, cheapest path.
- Litensi (`POST https://litensi.id/api/mail/order` with `api_id`/`api_key`/`zone`/`site`): `site` must
  be a site already registered on that account (e.g. `regolo.ai`) or every zone answers `BAD ZONE`;
  zones/prices come from `POST /api/mail/prices {site}` (outlook.com ≈ Rp168, 98k stock). `getstatus`
  returns `{status, message, full_message}` and sits at `WAITING` with empty bodies until mail lands;
  the receive window is minutes, so read `expires_at` at order time. Unused orders refund in full via
  `setstatus <order_id> CANCELED` — the first call can answer `Error Lock! try again`, retry after a
  few seconds and confirm the balance went back up. Never assume delivery: piccoma.jp mail stayed
  missing in purchased outlook.com inboxes past 10 minutes, so cancel unused orders instead of idle-waiting.

#### Email address rules at signup

- One address = one account. Re-submitting a registered address returns the generic error page
  (title `ピッコマ…`, body `エラー | ピッコマWEBのホームへ`), never an "already registered" line —
  read that page as "address taken".
- `+` aliases are rejected with the same generic error page; dots in a Gmail local part are accepted
  (`name.201.extra@gmail.com`). Gmail ignores dots, so the mail still lands in the base inbox — that is
  how a second Piccoma account rides on one Gmail address.
- To tell "address rejected" from "proxy IP throttled", submit a random throwaway address on a fresh
  session: if that reaches 認証メールを送信しました, the block is the address, not the IP.

### Scrambled pages (`isScrambled: true`)

Piccoma's viewer HTML declares `_pdata_.isScrambled` plus per-image `{path, width, height}`. When
`isScrambled` is true the served JPEG is cut into a 50 px tile grid whose tiles were shuffled
server-side per image; the viewer undoes it in canvas. Facts worth trusting, verified against the
real bundle and the real viewer:

- Tile geometry is `ceil(W/50) x ceil(H/50)` on the **served** image, tiles grouped by exact
  `width-height` (the right/bottom edge tiles are narrower/shorter and are shuffled in their own
  groups).
- The CDN always answers **1597x2259** for this title regardless of `User-Agent`, `Referer` or
  `Accept`; the `2480x3508` in `_pdata_` is metadata only. Do not hunt for a bigger variant, and do
  not unscramble assuming the declared size.
- Seed: `checksum` = second-to-last path segment of the image URL; `seed_raw` = rotate the checksum
  right by `sum(digits of ?expires=) % len(checksum)`; final seed = `dd(seed_raw)`, a wasm transform —
  it is **not** the identity, so never skip it.
- `dd` = byte-wise XOR with a Galois LFSR. It has **two** parameter sets and branches on an wasm
  env check: JP site → `(seed 37, tap 11)`, local mirror on 127.0.0.1 → `(32, 53)` (wrong seed, still
  renders as mosaic). Implement in Python (10 lines, in the reference) — do **not** call `window.dd`
  from a local harness.
- Tile permutation = `shuffleSeed.shuffle(range(n), seed)` = plain Fisher–Yates with `seedrandom(seed)`;
  Node `seedrandom@3.0.5` reproduces the browser exactly.
- `unscrambleImg(img, 50, seed)` returns `[canvas, ctx]`, not a canvas — take `[0]`.
- **Validate with a seam metric, not by eye.** Mean `|row(y) - row(y-1)|` at `y % 50 == 0` versus
  the interior: a correctly unscrambled page drops to interior level (~6), a still-scrambled one
  sits ~70. Run it before building the PDF, and again on the PDF's pages.

SOLVED end-to-end (verified on ep01–ep05, 63 pages: seam 71 → 7, pages readable).
Use `scripts/unscramble_pages.py` (self-contained: seeds from `--urls` or `--seed`, node oracle +
`vendor/seedrandom.js` beside it, `--rebuild` for PDF/CBZ, `--seam` to verify the metric).
Full algorithm, the LFSR `dd` code and pitfalls: `references/scrambled-pages.md`.
Recon 2026-12-18 for the paid ep08–ep10 (endpoint matrix, `<Y>` prefix structure, kuji state):
`references/recon-220505.md`.

### Pitfalls that cost real time

- **A PDF that looks shredded is not a corrupt download.** Check `_pdata_.isScrambled` and the
  per-file JPEG tail (`ff d9`) instead of re-downloading: scrambled pages pass every integrity test
  and still look mangled, while a genuinely truncated page is missing only its EOI marker.
- **Signed image URLs expire** (`expires=` epoch in the URL, ~24 h). Download in the session you
  scraped the viewer; if you come back later, re-fetch the viewer page for fresh links.
- **`xargs -I{} sh -c '{}'` breaks on the quotes** inside these URLs (`-o: not found`, exit 0).
  Use `curl -K <cfg>` with `--parallel`, or `sh -c` with the command as `$0`.
- **`execute_code` has a 5-minute cap and loses kernel state on timeout.** Run bulk downloads via
  `terminal(timeout=600)`; one page over a free proxy can take 40 s, so 40 pages single-threaded
  is guaranteed to time out.
- **Free proxies die mid-run.** Validate each batch by file count + `find -size 0`; a proxy that
  drops out leaves missing or short pages while `curl` still exits 0 per URL.
- The page list is in the server-rendered viewer HTML — don't hunt for a private JSON API; there is
  no `/web/api/` route on this frontend.
- **`/web/acc/login` is 404.** The email login form lives at `/web/acc/email/signin` (GET the form,
  POST `email`+`password` to the same path, expect 302 to `/web/`); `/web/acc/signin` is a
  JS-rendered provider chooser with no `<form>`.
- **Nickname is part of registration, not decoration** — `register_result` rejects an empty one, and
  the profile page echoes it back; use plain letters to avoid the inappropriate-string (610) and
  birthday (611) rejections.

### Report shape the user expects

Numbers first, then artifact paths, then one next step. Concretely: title/author/publisher/
serialisation/likes; the **whole** episode table (no, episode id, price, free/wait-free/paid, page
count, which ones were actually downloaded); total cost to unlock the rest (e.g. "3 × 55 pt ≈ ¥165");
file list with sizes; and the related-works lists. Say plainly which episodes are still locked and
what unlocks them (login vs wait-free timer vs points) instead of implying the dump is complete.

For every account created, report email / password / nickname plus the proof it works
(`is_authenticated: 'Y'` with the nickname echoed on `/web/acc/profile`), which episodes that
account unlocked, and where the credentials live (`~/piccoma/<PID>/account.txt`, cookie jars in
`~/piccoma/accounts/<name>.txt`). The user tracks these accounts themselves later.

When the question is "is there a hole?" (can a paid chapter be pulled without paying), answer with a
**tamper matrix**: one line per probe with the status code or byte result (`expires` bumped → 404,
`cs` replaced → 206, signature from another episode on this path → 206 + same md5, path ids guessed →
404). Then say plainly what is proven, what is merely unguessable, and the single artefact that proves
the chain (an md5-identical page). The user reads status codes and md5s, not adjectives — do not
hedge with "mungkin/could be" when a probe can answer it in one request.
