#!/usr/bin/env python3
"""Grab unlocked Piccoma chapters (free / wait-free ticket / already bought) using EVERY
account cookie jar in ~/piccoma/accounts/*.txt (Netscape format, one file per account).

Usage:  python3 grab_next.py            # from cron or a terminal, no args
        put a copy in ~/.hermes/scripts/ when the Hermes cron runner calls it

The chapter table (EPS) is per title — edit it for a new product id, and keep BASE in sync.
Safe to run on a schedule: episodes whose epNN/ already holds JPEGs are skipped, and an
episode stays untouched until some account returns a page list for it.
"""
import os, re, glob, zipfile, subprocess, datetime, sys
from PIL import Image, ImageFile
ImageFile.LOAD_TRUNCATED_IMAGES = True

HOME = os.path.expanduser('~/piccoma')
PID = '220505'
BASE = os.path.join(HOME, PID)
ACCTS = sorted(glob.glob(os.path.join(HOME, 'accounts', '*.txt')))
LOG = os.path.join(BASE, 'grab.log')
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
# known-good JP proxy pool first; the downloader appends freshly discovered ones
KNOWN = ["116.80.96.100:3172", "116.80.96.107:3172", "116.80.96.104:3172",
         "116.80.96.108:3172", "116.80.96.95:3172", "116.80.96.103:3172"]
EPS = {}  # {episode_no: episode_id}  -- fill from the /episodes page, e.g. {5: '6756638'}


def log(msg):
    line = f"[{datetime.datetime.now().isoformat(timespec='seconds')}] {msg}"
    print(line, flush=True)
    os.makedirs(BASE, exist_ok=True)
    with open(LOG, 'a') as fh:
        fh.write(line + '\n')


def proxies():
    out = list(KNOWN)
    for url in ("https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/countries/JP/data.txt",
                "https://api.proxyscrape.com/v2/?request=getproxies&protocol=http&country=JP&timeout=10000&anonymity=all"):
        try:
            r = subprocess.run(["curl", "-sS", "--max-time", "15", url],
                               capture_output=True, text=True)
            for ln in r.stdout.splitlines():
                ln = ln.strip().replace('\r', '').replace('http://', '')
                if ln and not ln.startswith(('socks', 'https')) and ln not in out:
                    out.append(ln)
        except Exception:
            pass
    return out


def fetch(url, out, jar, timeout=45):
    """GET url through the proxy pool with one account's cookie jar. Returns proxy or None."""
    for p in proxies()[:14]:
        cmd = ["curl", "-sS", "--max-time", str(timeout), "-x", f"http://{p}", "-A", UA,
               "-b", jar, "-c", jar, "-L", "-o", out, "-w", "%{http_code}", url]
        try:
            code = subprocess.run(cmd, capture_output=True, text=True,
                                  timeout=timeout + 20).stdout.strip()
        except Exception:
            code = "000"
        if code == "200":
            return p
    return None


def page_urls(html):
    urls = []
    for u in re.findall(r'//pcm\.kakaocdn\.net/[^"\']+', html):
        u = u.replace('&amp;', '&')
        if u not in urls:
            urls.append(u)
    return urls


def grab(no, eid):
    d = os.path.join(BASE, f"ep{no:02d}")
    os.makedirs(d, exist_ok=True)
    tmp = f"/tmp/piccoma_ep{no}.html"
    for jar in ACCTS:
        if not fetch(f"https://piccoma.com/web/viewer/s/{PID}/{eid}", tmp, jar):
            continue
        urls = page_urls(open(tmp, encoding='utf-8', errors='replace').read())
        if not urls:
            log(f"ep{no:02d}: {os.path.basename(jar)} -> masih terkunci")
            continue
        cfg = []
        for i, u in enumerate(urls, 1):
            cfg.append(f'url = "https:{u}"')
            cfg.append(f'output = "{d}/{i:02d}.jpg"')
        cfgpath = f"/tmp/piccoma_ep{no}.cfg"
        open(cfgpath, 'w').write('\n'.join(cfg) + '\n')
        # never a shell loop: curl -K + --parallel; the signed URLs break xargs quoting
        subprocess.run(["curl", "-K", cfgpath, "--parallel", "--parallel-max", "6", "-sS",
                        "-A", "Mozilla/5.0", "-o", "/dev/null"], capture_output=True)
        files = sorted(glob.glob(f"{d}/*.jpg"))
        if len(files) != len(urls):
            log(f"ep{no:02d}: partial {len(files)}/{len(urls)} via {os.path.basename(jar)}")
            continue
        imgs = [Image.open(f).convert('RGB') for f in files]
        imgs[0].save(os.path.join(BASE, f"ep{no:02d}.pdf"), 'PDF', save_all=True,
                     append_images=imgs[1:], resolution=150)
        with zipfile.ZipFile(os.path.join(BASE, f"ep{no:02d}.cbz"), 'w', zipfile.ZIP_STORED) as z:
            for f in files:
                z.write(f, os.path.basename(f))
        log(f"ep{no:02d}: OK {len(files)} halaman via {os.path.basename(jar)} -> PDF+CBZ")
        return True
    return False


def main():
    if not EPS:
        log("EPS kosong - isi tabel episode dulu")
        return 1
    log(f"=== grab_next: {len(ACCTS)} akun, {len(EPS)} episode dipantau ===")
    for no, eid in EPS.items():
        if glob.glob(os.path.join(BASE, f"ep{no:02d}", "*.jpg")):
            continue
        if not grab(no, eid):
            log(f"ep{no:02d}: tetap terkunci di semua akun")
    return 0


if __name__ == '__main__':
    sys.exit(main())
