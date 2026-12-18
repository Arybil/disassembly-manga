#!/usr/bin/env python3
"""Unscramble Piccoma (ピッコマ) scrambled episode pages — reusable CLI.

Why the images look shredded
----------------------------
When the viewer HTML has `_pdata_.isScrambled: true`, each CDN JPEG is the page cut
into 50px tiles and shuffled. The viewer un-shuffles it in canvas:

    seed      = dd(rotate_right(checksum, sum(digits of expires) % len(checksum)))
    dd(s)     = byte-wise XOR with a Galois LFSR, seed=37 tap=11 (the JP branch of the
                wasm `dd`; a page mirrored on 127.0.0.1 takes the seed=32 tap=53 branch
                instead and silently yields a wrong seed — never call window.dd locally)
    checksum  = second-to-last path segment of the image URL, e.g.
                .../dna/<a>/<b>/TMA0ONQGIR2BN@8VV1Z2LD/i00001.jpg?credential=..&expires=..&signature=..
    perm(n)   = seedrandom(seed) Fisher-Yates: floor(rnd()*pool.length), splice out
                (node seedrandom@3.0.5 == the browser's shuffleSeed, vendored in scripts/vendor)
    tiles     = 50px grid over the SERVED image, grouped by exact w-h in insertion order
                (1597x2259 -> 50x50 n=1395, 47x50 n=45, 50x9 n=31, 47x9 n=1);
                group cols = index of first tile whose y differs from tiles[0].y, else n
                for d in 0..n-1: g = perm[d]; b = g // cols
                    src = (x0 + (g - b*cols)*w, y0 + b*h)  ->  dest = tiles[d]

Usage
-----
  # whole episode dir, seed read from the signed image URLs (or from a saved html/list)
  unscramble_pages.py --dir ~/piccoma/<PID>/ep04 --urls /tmp/pcv/urls_ep04.json --rebuild

  # explicit seed (e.g. from report json), no urls needed
  unscramble_pages.py --dir ~/piccoma/<PID>/ep04 --seed EULA0OOPGHR2BOA8WV1Z3M --rebuild

  # just the metric (scrambled ~70, fixed ~7; interior lines ~5.8)
  unscramble_pages.py --seam ~/piccoma/<PID>/ep04/01.jpg
  unscramble_pages.py --seed-from-url 'https://pcm.kakaocdn.net/.../i00001.jpg?...'

Safety: originals are copied to a backup dir (default: <parent>/raw_scrambled/<ep>/) before
being overwritten; the writer uses a temp file + os.replace so a crash never leaves a half JPEG.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

from PIL import Image, ImageFile

ImageFile.LOAD_TRUNCATED_IMAGES = True
BLOCK = 50
HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------- seed / crypto

def dd(s, seed=37, tap=11):
    """Piccoma wasm `dd`: Galois LFSR keystream XOR (involution). JP branch = (37, 11)."""
    d = seed
    out = bytearray()
    for ch in s.encode('utf-8'):
        b = d & 1
        d = (d >> 1) ^ (tap if b else 0)
        out.append(ch ^ b)
    return out.decode('utf-8')


def seed_from_url(url, variant=(37, 11)):
    """seed, checksum, expires from a signed pcm.kakaocdn.net image URL."""
    path, _, query = url.partition('?')
    cs = path.split('/')[-2]
    exp = re.search(r'expires=(\d+)', query).group(1)
    k = sum(int(c) for c in exp) % len(cs)
    raw = cs + cs if k == 0 else cs[-k:] + cs[:-k]
    return dd(raw, *variant), cs, exp


def node_perms(jobs):
    """{(seed,n): [perm]} via scripts/perm_batch.js (node + vendored seedrandom)."""
    payload = json.dumps({'jobs': [{'seed': s, 'n': n} for s, n in jobs]})
    r = subprocess.run(['node', 'perm_batch.js'], input=payload, text=True,
                       capture_output=True, cwd=HERE)
    if r.returncode != 0:
        raise RuntimeError('node perm_batch.js failed: ' + r.stderr[-400:])
    return {(k.split('|')[0], int(k.split('|')[1])): v for k, v in json.loads(r.stdout).items()}


# ---------------------------------------------------------------- tiles

def groups_for(W, H, block=BLOCK):
    """[(key, [(x,y,w,h)...])] grouped by w-h in row-major insertion order."""
    cw, ch = (W + block - 1) // block, (H + block - 1) // block
    groups, order = {}, []
    for idx in range(cw * ch):
        rr, cc = divmod(idx, cw)
        x, y = cc * block, rr * block
        w = block - (0 if x + block <= W else x + block - W)
        h = block - (0 if y + block <= H else y + block - H)
        key = f'{w}-{h}'
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append((x, y, w, h))
    return [(k, groups[k]) for k in order]


def unscramble(im, seed, perms):
    W, H = im.size
    out = Image.new(im.mode, (W, H), (255, 255, 255) if im.mode == 'RGB' else 255)
    for key, tiles in groups_for(W, H):
        n = len(tiles)
        p = [0] if n == 1 else perms[(seed, n)]
        cols, y0 = n, tiles[0][1]
        for r in range(1, n):
            if tiles[r][1] != y0:
                cols = r
                break
        x0, y0 = tiles[0][0], tiles[0][1]
        for d, (X, Y, w, h) in enumerate(tiles):
            g = p[d]
            b = g // cols
            sx, sy = x0 + (g - b * cols) * w, y0 + b * h
            out.paste(im.crop((sx, sy, sx + w, sy + h)), (X, Y))
    return out


def seam(path_or_img, block=BLOCK):
    """(seam, interior): mean |row[y]-row[y-1]| on tile borders vs inside tiles."""
    import numpy as np
    im = path_or_img if isinstance(path_or_img, Image.Image) else Image.open(path_or_img)
    g = np.asarray(im.convert('L'), dtype=np.float32)
    d = np.abs(np.diff(g, axis=0)).mean(axis=1)
    ys = np.arange(1, len(d) + 1)
    return float(d[(ys % block) == 0].mean()), float(d[(ys % block) != 0].mean())


# ---------------------------------------------------------------- inputs

def load_urls(src):
    """URL list from a JSON list, a {anything: [...]} JSON, or a newline-separated file."""
    with open(src) as f:
        txt = f.read().strip()
    try:
        data = json.loads(txt)
    except json.JSONDecodeError:
        return [l.strip() for l in txt.splitlines() if l.strip().startswith('http')]
    if isinstance(data, dict):
        for v in data.values():
            if isinstance(v, list) and v and isinstance(v[0], str):
                return v
        raise SystemExit(f'no URL list in {src}')
    return data


def page_index(url):
    m = re.search(r'i(\d+)\.jpg', url)
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------- pipeline

def run(args):
    if args.seam:
        for p in args.seam:
            s, i = seam(p)
            print(f'{p}\tseam={s:.2f}\tinterior={i:.2f}\t{"OK" if s < 30 else "STILL SCRAMBLED"}')
        return

    if args.seed_from_url:
        seed, cs, exp = seed_from_url(args.seed_from_url)
        print(json.dumps({'seed': seed, 'checksum': cs, 'expires': exp}))
        return

    if not args.dir:
        raise SystemExit('need --dir (or --seam / --seed-from-url)')
    files = sorted(f for f in os.listdir(args.dir) if f.lower().endswith(('.jpg', '.jpeg', '.png')))
    if not files:
        raise SystemExit(f'no images in {args.dir}')
    files.sort(key=lambda f: (int(re.sub(r'\D', '', f) or 0), f))

    seed = args.seed
    if args.urls:
        urls = load_urls(args.urls)
        seeds = {seed_from_url(u)[0] for u in urls}
        if len(seeds) != 1:
            raise SystemExit(f'mixed seeds in URL list: {seeds}')
        seed = seeds.pop()
        if len(urls) != len(files):
            raise SystemExit(f'{len(urls)} urls vs {len(files)} files in {args.dir}')
        bad = [(f, page_index(u)) for f, u in zip(files, urls)
               if page_index(u) is not None and int(re.sub(r'\D', '', f) or 0) != page_index(u)]
        if bad:
            raise SystemExit(f'file/url index mismatch: {bad[:5]}')
    if not seed:
        raise SystemExit('need --urls or --seed')

    sizes = {Image.open(os.path.join(args.dir, f)).size for f in files}
    jobs = set()
    for W, H in sizes:
        for _, tiles in groups_for(W, H):
            if len(tiles) > 1:
                jobs.add((seed, len(tiles)))
    perms = node_perms(sorted(jobs))

    ep_name = os.path.basename(os.path.normpath(args.dir))
    backup = args.backup or os.path.join(os.path.dirname(os.path.normpath(args.dir)),
                                         'raw_scrambled', ep_name)
    os.makedirs(backup, exist_ok=True)
    before, after, bad_pages = [], [], []
    for fn in files:
        p = os.path.join(args.dir, fn)
        bk = os.path.join(backup, fn)
        if not os.path.exists(bk):
            shutil.copy2(p, bk)
        im = Image.open(p).convert('RGB')
        s0 = seam(im)[0]
        out = unscramble(im, seed, perms)
        s1 = seam(out)[0]
        if args.dry_run:
            print(f'{fn}\tbefore={s0:.2f}\tafter={s1:.2f}')
        else:
            tmp = p + '.tmp.jpg'
            out.save(tmp, quality=args.quality, subsampling=0)
            os.replace(tmp, p)
        before.append(s0)
        after.append(s1)
        if s1 > 30:
            bad_pages.append((fn, round(s1, 2)))
    print(f'{args.dir}: seed={seed} pages={len(files)} '
          f'seam {sum(before)/len(before):.1f} -> {sum(after)/len(after):.1f} '
          f'(max {max(after):.2f}){"  BAD:" + str(bad_pages) if bad_pages else ""}')

    if args.rebuild and not args.dry_run:
        epr = os.path.dirname(os.path.normpath(args.dir))
        imgs = [Image.open(os.path.join(args.dir, f)).convert('RGB') for f in files]
        pdf = os.path.join(epr, ep_name + '.pdf')
        imgs[0].save(pdf, save_all=True, append_images=imgs[1:], resolution=150)
        cbz = os.path.join(epr, ep_name + '.cbz')
        with zipfile.ZipFile(cbz, 'w', zipfile.ZIP_STORED) as z:
            for f in files:
                z.write(os.path.join(args.dir, f), f)
        print(f'  rebuilt {pdf} ({os.path.getsize(pdf)/1e6:.1f} MB), {cbz} ({os.path.getsize(cbz)/1e6:.1f} MB), {len(files)} pages')

    if args.report:
        rep = {'seed': seed, 'pages': len(files), 'seam_before_avg': round(sum(before)/len(before), 2),
               'seam_after_max': round(max(after), 2), 'bad_pages': bad_pages}
        with open(args.report, 'w') as f:
            json.dump(rep, f, indent=1)
        print('  report ->', args.report)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dir', help='episode folder with the downloaded page JPGs')
    ap.add_argument('--urls', help='JSON list of signed image URLs (or saved text with one URL/line)')
    ap.add_argument('--seed', help='episode seed (alternative to --urls)')
    ap.add_argument('--backup', help='backup dir for scrambled originals (default ../raw_scrambled/<ep>)')
    ap.add_argument('--rebuild', action='store_true', help='also rebuild <ep>.pdf and <ep>.cbz one level up')
    ap.add_argument('--report', help='write a small JSON report here')
    ap.add_argument('--dry-run', action='store_true', help='measure only, do not write files')
    ap.add_argument('--quality', type=int, default=95)
    ap.add_argument('--seam', nargs='+', help='just print the seam metric for image(s)')
    ap.add_argument('--seed-from-url', help='print the seed/checksum/expires for one signed URL')
    args = ap.parse_args()
    run(args)


if __name__ == '__main__':
    main()
