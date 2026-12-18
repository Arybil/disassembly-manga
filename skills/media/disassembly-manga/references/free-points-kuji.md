# Piccoma WEB 毎日くじ (free-point lottery) — probe notes 2026-12

Goal: kumpulkan poin gratis buat buka chapter `status_point` tanpa bayar.
Event: https://piccoma.com/web/event_detail/16442 ("ハズレなしで3回当たる！ピッコマWEB 毎日くじ", 2024/06/19 ~ 2027/01/31).

## Endpoint & state
- Draw: `POST /web/campaign/daily_lottery` (butuh cookie login + `X-CSRFToken` dari cookie `csrftoken`, `X-Requested-With: XMLHttpRequest`). Body kosong.
- GET endpoint ini -> `405`. Hanya POST.
- Response: `{"status": 0|1|3|403|562, "data": {...}}`
  - `0` = sukses (data = hadiah)
  - `3` = 「報酬は受け取り済みです」 (dari mapping di JS event)
  - `562` = belum login
- Halaman event menyisipkan `_evInitData_ = { user_status, event_status, lottery_api_url, current_ticket, remaining_mission, remaining_ticket }`.
  PENTING: nilai di HTML ini **statis/default** (selalu `current_ticket: 0, remaining_mission: 3, remaining_ticket: 3`),
  jadi JANGAN dipakai sebagai alat ukur misi. State live datang dari fetch di dalam React (tidak ada string `/web/campaign` di bundle event).
- Tiket didapat dari "baca 3 作品" (teks: 「あと3作品読んでくじ券3枚GET!」).

## Yang sudah dicoba (2026-12-18, akun birezky19)
- Buka 3 viewer trial (`/web/viewer/s/<pid>/<eid>`): misi tidak berubah, draw tetap `status 3`.
- Buka episode gratis asli via tombol `#js_readFirstEpisode` di halaman produk (contoh 4127 -> `/web/viewer/4127/2318962`, 24 img, `POST /web/user/access`):
  episode ini tercatat sebagai `last_read` di daftar episode, TAPI draw tetap `status 3`.
- `POST /web/viewer/end` (beacon "selesai baca"): `404` untuk payload `{product_id, episode_id}` — bentuk payload belum ketemu.
- `/web/present` hanya berisi kupon 90% (id 4433, s/d 2026/12/25); `/web/present?present_type=G` -> 「ギフト券がありません」.
- `/web/point/user_info` -> `total_point_amt: 0`.
- `GET /web/coupon` -> 404 (halaman tidak ada).

## Infrastruktur akses (region JP)
- Tor + `ExitNodes {jp}` + `StrictNodes 1` jalan (exit Osaka), tapi piccoma.com & pcm.kakaocdn.net **timeout** lewat Tor.
- Proxy publik cepat mati. Alur yang dipakai:
  1. `scan_heavy.py` — ambil daftar dari TheSpeedX/monosans/proxy-list.download/geonode, tes `GET https://piccoma.com/web/` (>20KB) lalu `GET /web/product/4127?etype=episode` (>100KB). Hasil: `~/piccoma/jp_heavy.txt` (biasanya cuma 0-5 proxy hidup dari ~3.5k kandidat).
  2. `kuji_daily.py <akun>` — pilih proxy hidup, buka event, klik `#js_readFirstEpisode` untuk karya target, lalu 3x draw. Log: `~/piccoma/kuji.log`, state: `~/piccoma/kuji_state.json`.
  3. `kuji_all.sh` — wrapper harian untuk 4 akun (dipanggil cron `ea3170e7dd1f` @ 00:05 UTC = 09:05 JST).
- Chrome untuk automation: `~/.hermes/tools/chromium-1208/chrome-linux64/chrome` + `--remote-allow-origins=*` (wajib, kalau tidak CDP hang).
- `websockets.sync.client.connect` + `recv(timeout=2)` loop; jangan pakai `ws.recv()` tanpa timeout (bisa hang).

## Aturan resmi (dari teks 注意事項 di halaman event)
- Tiket didapat HANYA dari episode bertanda 「待てば¥0」 (WEB wait-free) yang dibaca lewat 「『待てば¥0』で読む」 SAMPAI HALAMAN TERAKHIR (layar tap hati).
- TIDAK dihitung: 試し読み (trial), episode bertanda 「¥0」, 「¥0+」券, dan baca pakai poin. 巻読み juga tidak dihitung.
- Maksimal 3 tiket/hari; 1 tiket = 1 undian. Hadiah: poin ATAU item time-saving. Poin hanya bisa dipakai di Piccoma WEB.
- Tiket harus diambil dengan menekan tombol 「くじを引く」 di halaman event.

## Karya target yang punya episode 待てば¥0 (cek 2026-12-18)
- 軍人婿さんと大根嫁さん (158292): `4575561` 第2話(1), `4575562` 第2話(2)
- 101回目の告白 (183031): `5475633` 第4話, `5475637` 第5話
- 4127, 112345, 87405, 67286: cuma `status_free` (¥0) — TIDAK dihitung.
- Klaim akses WF: `POST /web/user/access` (product_id, episode_id, referrer_type=WF) -> `status 21000` + `waitfree_period: 82800` (23 jam). Setelah itu viewer `/web/viewer/s/<pid>/<eid>` terbuka normal.

## Kendala teknis terakhir
- Reader Piccoma memakai container scroll internal; `window.scrollBy` tidak mempan. `Input.dispatchTouchEvent` (swipe atas) berhasil bikin `scrollTop` naik (5054), tapi untuk episode 165 halaman perlu ratusan swipe -> belum sampai halaman terakhir, tiket tetap 0.
- Belum ketemu beacon "selesai baca": tidak ada POST `/web/*` yang terkirim saat swipe; `/web/viewer/end` (404) kemungkinan bukan endpoint yang dipakai versi web ini.
- Proxy: HARUS keluar dari IP Jepang. Cek cepat: `GET https://www.cloudflare.com/cdn-cgi/trace` lewat proxy -> `loc=JP`. Proxy global bisa akses `/web/` tapi viewer menampilkan halaman "本ページは日本国内でのみ閲覧いただけます".

## Kesimpulan
Kuji ada dan gratis, tapi kredit "baca 3 作品" belum terbukti masuk lewat web automation; sampai itu ketemu, jalur gratis yang pasti tetap
`待てば¥0` (wait-free) yang dipantau `check_free.py` + cron `cf7a84575a21`.
