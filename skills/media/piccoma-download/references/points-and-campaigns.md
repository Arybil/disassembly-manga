# Free credit, coupons and the endpoint map (Piccoma web)

How to answer "can this paid chapter be opened for less / for free" without re-probing the site.
All calls need the JP proxy plus a logged-in cookie jar (`~/piccoma/accounts/<name>.txt`) and the
`X-CSRFToken` header copied from the `csrftoken` cookie; `Referer` should be the page you came from.

## Read the frontend's own route map instead of guessing endpoints

`/static/web/js/viewer/pcm_web_viewer_v33.0.js` (and the product bundle `pcm_web.js`) contain a literal
`api:{ … }` object with every route the site uses. Grep it once and you have the whole surface:

```
viewerEnd:/web/viewer/end                 myMenuPoint:/web/point/user_info
userAccess:/web/user/access               userAccessEvent:/web/user/access_event
buyBulk:/web/point/use/buy_bulk           buyBulkCheck:/web/user/bulk_access
ticketGiftReceiveAll:/web/ticket_gift/receive/all
giftcodePoint:/web/point/receive/serial   ReceiveCheck:/web/point/receive/gift
checkTimeSaving:/web/time_saving/check    useTimeSaving:/web/time_saving/use
directBuyInfo:/web/point/direct/buy/info  directBuyItem:/web/point/direct/buy_item
coinBuyInfo:/web/coin/buy/info            coinBuyItem:/web/coin/buy_item
```

No `/web/api/` namespace exists — page data is server-rendered, actions are these form posts.

## Balance and history

- `GET /web/point/user_info` → `data.point_user.total_point_amt` / `point_amt` / `gift_point_amt`, plus
  `one_month_expire_point`, `time_saving_amount`. Cheapest truth check for "do we have points".
- `GET /web/point/history` — purchase/consume log; empty here means nothing was ever bought or granted.
- `/web/point/direct/buy/info` and `/web/coin/buy/info` answer **405** to GET and to plain
  form/JSON POST from a scripted session (they expect the site's own XHR shape), so do not quote
  point-package prices you could not actually read — drive the buy page through a browser if the number
  matters.

## Daily lottery (ピッコマWEB 毎日くじ) — 3 no-blank draws per day

- Lives on an event page `/web/event_detail/<id>`; the page inlines
  `var _evInitData_ = { user_status, event_status, lottery_api_url:'/web/campaign/daily_lottery',
  current_ticket, remaining_mission, remaining_ticket }` and a `_contentData_.productList` of the
  **target works** (18 titles on the one probed).
- Draw = `POST <lottery_api_url>` with no body, CSRF header set. Response `{status, data}`:
  `0` = prize delivered (read `data`), `3` = 報酬は受け取り済み / nothing to draw, `1` = generic error,
  `403` = target work list changed, `562` = not logged in. Status `3` on a fresh session means **no ticket
  earned yet** (`current_ticket: 0`), not "already claimed today" — check the ticket counter before
  concluding the campaign is used up.
- Tickets come from the mission: read `remaining_mission` target works that day. Read tracking is a **JS
  beacon** — a plain `GET /web/viewer/s/<pid>/<eid>` does *not* register (the work never appears in
  `/web/bookshelf/history`, and the draw keeps answering `3`). The viewer has to run its own JS through to
  the end of the episode (`/web/viewer/end` is the endpoint it calls), so this needs a real browser with the
  account cookies, not curl. Do not report "no free points" from a curl-only attempt.
- `無料ポイントGET` in the header is `/web/offerwall/skyflag/entry` and resolves to an app-only notice on web;
  the lottery is the only point source that lives on the web frontend.

## Coupons decide the real price

`POST /web/user/access` (`product_id&episode_id&referrer_type=SH`) returns the purchase dialog JSON:
`point` (list price), `coupon[]` (e.g. id `4433`, 90% off → `difference_point 50`), `gift_ticket`,
`free_plus_ticket`, `bingefree_ticket`, `url`. A coupon attaches automatically, so a "55 pt × 3 chapters"
quote can really be 5 pt × 3 = 15 pt. Always read the dialog before quoting cost.

## Gift codes / serials

`POST /web/point/receive/serial` (`giftcodePoint`) is the serial-code redemption route; ギフト券 land under
`/web/present?present_type=G` and are claimed with `/web/point/receive/gift`. Both are worth one probe
before telling the user a chapter must be paid for — but an empty account really does hold nothing
(`ticket_gift/receive/all` → `3001`, `present?present_type=G` → ギフト券がありません).
