# Piccoma HTML structures

Verified against the `web` (desktop) frontend: server-rendered HTML, no `/web/api/` JSON routes.

## 1. Product page `/web/product/<PID>`

```python
cover  = re.search(r'og:image" content="([^"]+)"', html).group(1)
desc   = re.search(r'og:description" content="([^"]*)"', html).group(1)
ldjson = re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', html, re.S)
# ldjson[0] -> BreadCrumbList: [site, genre, author, publisher, product], each with name+item
# ldjson[1] -> Product: name, image, description, offers.lowprice, offers.category
```

The tag row (少年マンガ / 学園 / コミカライズ …) and the like count appear only as rendered text, not
as meta: strip tags, split lines, drop consecutive duplicates, then read the run of lines between
`作家名` and `詳細`. Carousel sections are the same flattened text after their heading
(`同じ作家の作品`, `この作品を読んだあなたへ`, `同じ掲載誌の作品`); each work is one line followed by
its `N話無料` / `N巻無料` badge line.

## 2. Episode list `/web/product/<PID>/episodes`

Split the body on `<li class="…"` and keep blocks containing `data-episode_id`:

```python
blocks = [b for b in re.split(r'<li class="[^"]*"', html) if 'data-episode_id' in b]
for b in blocks:
    eid   = re.search(r'data-episode_id="(\d+)"', b).group(1)
    title = re.sub(r'<[^>]+>', '', re.search(r'<h2>(.*?)</h2>', b, re.S).group(1)).strip()
    i     = b.find('PCM-epList_status')          # status div, ~200-400 chars
```

| status fragment | meaning |
|---|---|
| `<p class="PCM-epList_status_free"><span>&yen;0</span></p>` | free, readable without login |
| `<div class="PCM-epList_status_waitfree"><img alt="待てば&yen;0">` | wait timer (login required) |
| `<div class="PCM-epList_status_point"><p class="js_point">55</p>` | paid, price in points |

Do not read prices out of the flattened text: free rows print `¥0`, wait-free rows print nothing
and paid rows print a bare number, which is easy to mis-align with the episode above.

## 3. Viewer `/web/viewer/<PID>/<EPISODE_ID>`

Free episode: `200`, ~20-25 KB, page list embedded as protocol-relative signed CDN URLs.

```python
urls = []
for u in re.findall(r'//pcm\.kakaocdn\.net/[^"\']+', html):
    u = u.replace('&amp;', '&')
    if u not in urls:
        urls.append(u)
urls.sort(key=lambda x: re.search(r'i(\d+)\.jpg', x).group(1))
```

Typical shape: `//pcm.kakaocdn.net/dna/<a>/<b>/<c>/i00001.jpg?credential=…&expires=…&signature=…`.
Prefix `https:` and download directly — the CDN is not geo-fenced. A free 第1話 observed 15 images
at 1597×2259, ~1.5 MB each.

Locked episode: `302` to the login page, empty body, no `pcm.kakaocdn.net` string — report it as
gated instead of retrying.

## 4. Packing

```python
from PIL import Image, ImageFile
ImageFile.LOAD_TRUNCATED_IMAGES = True      # CDN JPEGs lack the EOI tail
imgs = [Image.open(f).convert('RGB') for f in sorted(glob.glob(f'{ep}/*.jpg'))]
imgs[0].save(f'{ep}.pdf', 'PDF', save_all=True, append_images=imgs[1:], resolution=150)
```

Verify: `data.count(b'/Type /Page') - data.count(b'/Type /Pages')` must equal the image count.
CBZ = `zipfile.ZipFile(..., ZIP_STORED)` over the numbered JPGs.
