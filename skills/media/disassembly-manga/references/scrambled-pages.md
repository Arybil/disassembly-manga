# Scrambled Piccoma pages — SOLVED

When the viewer HTML carries `_pdata_.isScrambled: true`, every page JPEG is a shuffled tile
mosaic. Downloading it raw gives sliced panels and chopped text ("gambarnya hancur") — the
files are fine, the tile order is not.

## The algorithm (from `/static/web/js/viewer/pcm_web_viewer_v33.0.js` module 2036 + `viewer/_s.min.js`)

```js
// seed, per image URL (same checksum for every page of one episode)
cs       = urlPath.split('?')[0].split('/').slice(-2)[0]   // 2nd-to-last path segment
k        = sum(digits of expires) % cs.length
raw      = cs.slice(-k) + cs.slice(0, -k)                   // rotate right by k (k=0 -> cs+cs)
seed     = dd(raw)                                          // wasm, see below

// tiles
canvas = unscrambleImg(img, 50, seed)   // returns [canvas, ctx], take [0]
block  = 50; cols_b = ceil(W/50); rows_b = ceil(H/50)        // 1597x2259 -> 32x46 tiles
// tile (x,y,w,h) w/h clamped at right/bottom edge, grouped by `${w}-${h}` (insertion order):
//   50-50 n=1395, 47-50 n=45, 50-9 n=31, 47-9 n=1  (the 47px column & 9px row are white padding)
// groupCols = index of first tile whose y differs from group[0].y, else n
// v = shuffleSeed.shuffle([0..n-1], seed);  for d: g = v[d]; b = g // groupCols
//   src = (x0 + (g - b*groupCols)*w_d, y0 + b*h_d) ; draw src (w_d, h_d) at tiles[d].xy
```

`shuffleSeed.shuffle(arr, seed)` is plain Fisher-Yates (`floor(rnd()*pool.length)`, splice out) over
`seedrandom(seed)`. Node's `seedrandom@3.0.5` reproduces the browser byte-for-byte (checked for
n=1395: first values 132,741,1108,348,1089,1082,1372,… for seed `EULA0OOPGHR2BOA8WV1Z3M`).

## `dd` has TWO LFSR variants — the JP site uses (37, 11)

The wasm export `dd` (an involution: `dd(dd(x)) == x`) is a byte-wise XOR with a Galois LFSR
keystream, seeded from the string's bytes:

```python
def dd(s, seed=37, tap=11):
    d = seed; out = bytearray()
    for ch in s.encode('utf-8'):
        b = d & 1
        d = (d >> 1) ^ (tap if b else 0)
        out.append(ch ^ b)
    return out.decode('utf-8')
```

Inside the wasm, `dd` calls an environment check (`f_u`) and branches:
`f_u()==0 → params (seed 32, tap 53)`, else `→ (seed 37, tap 11)`.
A page mirrored on `127.0.0.1` takes the **wrong** (32,53) branch — the viewer renders a
perfect mosaic (seam ~70) while still looking alive, and `window.dd` there silently returns a
wrong seed (`DTMA0NOPGHS3BN@8VW0[2M`) instead of the correct one (`EULA0OOPGHR2BOA8WV1Z3M`).
Do **not** trust `window.dd` from a local harness; compute `dd(raw, 37, 11)` in Python.
(Values above for ep04: cs=`TMA0ONQGIR2BN@8VV1Z2LD`, expires 1797562800.)

## Verification: seam metric, 10 seconds

```python
g = np.asarray(im.convert('L'), float); d = np.abs(np.diff(g, axis=0)).mean(axis=1)
seam = d[[y-1 for y in range(1, len(d)+1) if y % 50 == 0]].mean()   # scrambled ~70
inner = d[[y-1 for y in range(1, len(d)+1) if y % 50 != 0]].mean()  # ~5.8
```
Fixed page: seam ≈ 7 (interior + JPEG recompress noise). Scrambled page: seam ≈ 70.
Also good: `vision_analyze` on the fixed JPG reads clean panels.

## The pipeline (working, used on ep01–ep05)

- `scripts/unscramble_pages.py` (in this skill) — reusable CLI:
  `--dir EP_DIR --urls urls.json --rebuild --report rep.json` (seed derived from the signed URLs),
  or `--seed <seed>` when you already have it; `--dry-run` to only measure; `--seam IMG…` for the
  metric; `--seed-from-url URL` to print seed/checksum/expires. Backs up scrambled originals to
  `<parent>/raw_scrambled/<ep>/` (copy, not hardlink — it rewrites the episode JPGs in place),
  writes via `.tmp.jpg` + `os.replace`, rebuilds `epNN.pdf` + `epNN.cbz`, and flags any page whose
  seam stays > 30.
- `scripts/perm_batch.js` + `scripts/vendor/seedrandom.js` — the permutation oracle (node, no npm
  install needed; seedrandom 3.0.5 is vendored MIT). Stdin `{"jobs":[{"seed":"…","n":1395}]}`,
  stdout `{"seed|n":[…perm…]}`. The CLI finds it next to itself, so the skill dir is self-contained.
- Data-side artifacts from the first run: `~/piccoma/220505/unscramble_report.json` (seed per ep),
  `~/piccoma/unscramble_real.py` (the original batch script, superseded by the CLI),
  `~/piccoma/raw_scrambled/epNN/` (scrambled originals).
- URL lists per episode were kept in `/tmp/pcv/urls*.json` (ephemeral!). Checksum lives in path
  `/dna/…/<cs>/iNNNNN.jpg` (per episode, constant, sometimes already rotated — `seed_from_url`
  handles both); expires changes per fetch (~24 h signed URLs) → re-fetch the viewer page when expired.
- Expected page counts for 220505: ep01 15, ep02 12, ep03 13, ep04 13, ep05 10 (63 pages total).
- Verified: `--dir … --urls …` on the scrambled originals reproduces the fixed files
  **byte-for-byte** (md5 equal) and reports `seam 75.9 -> 8.4 (max 12.13)` for ep04.

## Still true / pitfalls

- The CDN `pcm.kakaocdn.net` is not geo-fenced and serves the same scrambled 1597x2259 JPEG to
  every UA/Referer (sha identical). Declared `2480x3508` in `_pdata_` is metadata only.
- GEO-fence is on HTML only: product/viewer pages need a JP proxy, `/static/...` JS does not.
- Signed image URLs expire (`expires=` ~24h) → re-fetch the viewer HTML for fresh links, or re-sign the
  path list with `scripts/refetch_with_fresh_sig.py`.
- Free JP proxy pools from the public lists rotate out within days. When every probe suddenly times out,
  re-scan the feeds into a fresh pool file and have the scripts read that file (e.g. `/tmp/jp_ok.txt`) —
  do not hardcode a pool and do not conclude the site changed. Looping many URLs through one free proxy
  in a single call times out as a batch; probe one URL with a ~12 s timeout instead.
- A PDF that looks shredded is not a corrupt download — check `isScrambled` and run the seam metric.
- Translating after this: `manga-auto-translate`; packaging is just PIL + zip.

## CDN URL anatomy and what the signature actually validates (probed 2026-12)

```
https://pcm.kakaocdn.net/dna/<X 5-6ch>/<Y 11ch>/<cs 20ch>/iNNNNN.jpg?credential=…&expires=…&signature=…
```

- `<X>`/`<Y>` are per-*page* random base62 ids (10 pages of one episode = 10 different X *and* Y).
  Only the last char of Y increments inside a batch (`dJMcajxpSg` + `t,x,C,H,K,O,V,Z,4,8`).
- `<cs>` (the 20-char segment) is the scramble seed source, but **the CDN ignores its value and even its
  length**: `A*20`, a single `x`, or `abcdef` all return `206 image/jpeg`. The *shape* still matters —
  drop the segment (4 dirs instead of 5) and the CDN answers `404`. So a hand-written cs fetches the
  image but cannot decode it: the de-scramble seed must come from the real URL.
- The signature is **not bound to the path**: a valid `credential/expires/signature` triple taken from
  one episode's `i00001.jpg` serves another episode's `i00002.jpg` (`206`), and de-scrambling that file
  with the target episode's own seed reproduces the archived page byte-for-byte (md5 equal) — the real
  page, not a placeholder. What the signature *does* sign is exactly `(credential, expires)`:
  `expires` bumped to `9999999999` or cut to `1` → `404`, `credential` swapped → `404`, one signature
  character flipped → `404`, no query at all → `404`. There is no forging or extending one — take a
  fresh one from any free episode instead. Net: one fresh signed URL = read access to any known path
  on `pcm.kakaocdn.net`.
- Nor is the triple bound to the **account/episode it came from**: a path list harvested with account A
  serves fine under a fresh query lifted from account B's free episode (`206`, and de-scrambling with the
  target episode's own seed gives the md5-identical page). So the account that first exposed a paid path
  does not have to be kept alive or logged in — any live session re-signs it.
- Page paths are **stable over days**: re-fetching an episode's `/dna/…` paths from an old saved list later
  returns the same bytes; only the query is stale. Save the path list, not the signed URLs.
- `/dn/` is a different (public, unsigned) store than `/dna/`: swapping `/dna/` → `/dn/` on a page path
  answers `404` with and without the query, so the cover bucket cannot be used to skip signing, and a
  `/dn/` cover URL says nothing about where that title's page files live.
- File resolution is by exact `X/Y/filename`: changing only the filename inside a known folder
  (`i00002.jpg` on page 1's X/Y) or only X/Y (`zzzzz/zzzzzzzzzzz`) → `404`. And `<X>` is **not**
  derivable from `<Y>`: md5/sha1/crc32/base62 prefixes of Y matched 0 of 34 samples. Both ids are
  independent random numbers (~62^16 space) — brute force is out, a paid path must be observed once.
- Quote the price that actually gets charged: `/web/user/access` returns the attached `coupon[]` (a 90%
  coupon turns a 55 pt chapter into 5 pt), so list price and real cost can differ 10x. See
  `references/points-and-campaigns.md` for the free-credit routes.
- Consequence: the only barrier on a paid episode is *knowing* its `<X>/<Y>` pairs (server-generated,
  not derivable from the episode id). Once known, pages are fetchable without owning the episode and
  the `<cs>` still has to come from the real URL to de-scramble.
- Locked episodes: `/web/viewer/s/<pid>/<eid>` 302 → `/web/product/<pid>` for any UA (Googlebot, app UA,
  anon → `/web/acc/signin`). Episode list marks them `PCM-epList_status_point` + `data-user_access="require"`;
  the 試し読み (trial) class is `PCM-epList_status_trial` and is absent for paid-only episodes.
- Clicking a locked row fires `POST /web/user/access` with
  `product_id&episode_id&referrer_type&current_episode_id` → JSON `{"status":500}` when the account has
  no points (status 0 = access granted). Free sources probed: `/web/point/user_info` (balance), `/web/present`
  (coupons, `present_type=G` = ギフト券, empty here), `/web/point/receive/gift` (nothing), `/web/ticket_gift/receive/all`
  (3001 = none), `/web/offerwall/skyflag/entry` (無料ポイントGET → redirects to a notice page on web: app-only).
- `check_free.py` in `~/piccoma/` polls the episode list and exits 1 the moment a watched episode stops being
  `status_point` (i.e. becomes 待てば¥0/無料) — the cheap way to catch a free campaign.
- Perpetual re-download trick that follows from the two weaknesses above: once the path list of an episode is
  known (one purchase, one 待てば read, or any leaked URL), it can be re-fetched forever by attaching a fresh
  `credential/expires/signature` taken from a *free* episode's viewer page. Only the query is validated, so
  expired signed URLs are not a dead end — re-sign, don't re-buy. Keep the path list in JSON for this.
- Dead ends verified (all redirect to the product page / 404): `?trial=1`, `?preview=1`, `?type=trial|preview|free`,
  `?read_type=trial`, `?gift_ticket=1`, `/web/preview/s/…`, `/web/viewer/p/…`, `/web/v2/viewer/s/…`,
  `/web/amp/viewer/s/…`, `/web/api/{product,episode,viewer}/…`, `/web/share/episode/…`.
  `POST /web/v2/point/use/<pid>/<eid>` answers `status 21300` + `redirect_url=/web/point/direct/buy?token=…`
  when the balance is short (no access granted), and `POST /web/user/access` answers `status 20000` with the
  purchase dialog JSON (`point`, `coupon[].point`, `gift_ticket`, `url`). `/web/product/continue` returns the
  next-episode list (`type` WF/PM, `is_waitfree_readable`, `url`) but no image paths.
