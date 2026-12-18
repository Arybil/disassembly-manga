#!/usr/bin/env python3
"""Re-sign known Piccoma CDN image paths with a fresh query from a free episode.

Why this works: pcm.kakaocdn.net validates only the (credential, expires, signature) triple and
ignores the path, so one signed URL from any currently readable episode fetches every path you
already know -- including paths of a paid episode archived earlier.
See references/scrambled-pages.md -> "CDN URL anatomy".

Usage:
  refetch_with_fresh_sig.py --paths paths.json --sig-from urls.json --out DIR [--limit N]
  refetch_with_fresh_sig.py --paths paths.json --sig-url "https://pcm.kakaocdn.net/dna/..." --out DIR

paths.json : JSON list of "/dna/X/Y/cs/i00001.jpg" or full CDN URLs (the query is stripped).
urls.json  : the signed URL list parsed out of a viewer page (any entry supplies the query).
--proxy / --proxy-file : optional JP http proxy (the CDN itself is not geo-fenced, usually unneeded).

Writes <out>/iNNNNN.jpg and prints "NNN size file" per page. Exit 0 only when every requested
file arrived as a JPEG (checked by the SOI magic, since the CDN answers 206 for partials).
"""
import argparse
import json
import os
import sys

import requests

CDN = "https://pcm.kakaocdn.net"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120 Safari/537.36",
    "Referer": "https://piccoma.com/web/",
}


def load_list(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        for key in ("urls", "pages", "paths", "data"):
            if isinstance(data.get(key), list):
                return data[key]
        raise SystemExit(f"{path}: dict without a urls/pages/paths list")
    return data


def to_path(item):
    """Accept a bare /dna/... path or a full signed URL; return the path only."""
    s = item if isinstance(item, str) else str(item)
    s = s.split("?", 1)[0]
    if s.startswith("http"):
        s = "/" + s.split("//", 1)[1].split("/", 1)[1]
    if s.startswith("//"):
        s = "/" + s.lstrip("/").split("/", 1)[1]
    return s


def signature_query(sig_from=None, sig_url=None):
    url = sig_url
    if not url:
        urls = [u for u in load_list(sig_from) if "signature=" in str(u)]
        if not urls:
            raise SystemExit(f"{sig_from}: no signed URL (needs credential=, expires=, signature=)")
        url = urls[0]
    if url.startswith("//"):
        url = "https:" + url
    if "?" not in url:
        raise SystemExit("signature source URL carries no query string")
    return url.split("?", 1)[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--paths", required=True, help="JSON list of paths or full CDN URLs")
    ap.add_argument("--sig-from", help="JSON list of signed URLs from a free episode's viewer page")
    ap.add_argument("--sig-url", help="one signed URL to copy the query from")
    ap.add_argument("--out", required=True, help="output directory")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--proxy", help="http proxy host:port")
    ap.add_argument("--proxy-file", help="file whose first line is host:port")
    ap.add_argument("--timeout", type=float, default=30.0)
    args = ap.parse_args()

    if not args.sig_from and not args.sig_url:
        ap.error("--sig-from or --sig-url is required")
    query = signature_query(args.sig_from, args.sig_url)
    paths = [to_path(p) for p in load_list(args.paths)]
    if args.limit:
        paths = paths[: args.limit]

    proxy = args.proxy
    if not proxy and args.proxy_file:
        with open(args.proxy_file, encoding="utf-8") as fh:
            proxy = fh.readline().strip()
    proxies = {"http": f"http://{proxy}", "https": f"http://{proxy}"} if proxy else None

    os.makedirs(args.out, exist_ok=True)
    bad = 0
    for path in paths:
        url = f"{CDN}{path}?{query}"
        name = os.path.basename(path) or "page.jpg"
        dest = os.path.join(args.out, name)
        try:
            res = requests.get(url, headers=HEADERS, proxies=proxies, timeout=args.timeout)
        except requests.RequestException as exc:
            print(f"ERR  {name} {type(exc).__name__}")
            bad += 1
            continue
        ok = res.status_code in (200, 206) and res.content[:2] == b"\xff\xd8"
        if ok:
            with open(dest, "wb") as fh:
                fh.write(res.content)
            print(f"{res.status_code} {len(res.content):>8} {dest}")
        else:
            print(f"{res.status_code} {len(res.content):>8} {name} NOT-JPEG")
            bad += 1
    print(f"-- {len(paths) - bad}/{len(paths)} pages ok -> {args.out}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
