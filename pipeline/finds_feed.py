"""Product feed for finds.pickixo.com (Pickixo Finds, AliExpress buying guides).

The daily guide is written by Claude from a scheduled task with no API keys, so this
GitHub workflow (.github/workflows/finds.yml) fetches the products for it: for the next
topics in sites/finds/content/topics.json that have no feed yet, it asks the AliExpress
Affiliate API for best sellers per keyword, with promotion links under tracking ID
"Blog" (config: TRACKING_ID), and writes sites/finds/feed/<topic-id>.json.

A guide may only recommend products from its topic's feed, so every link on the site is
a real promotion link from AliExpress, never one typed by hand.

    python -m pipeline.finds_feed            fill feeds for the next AHEAD topics
    python -m pipeline.finds_feed --refresh  also re-fetch feeds older than 20 days"""

import datetime
import json
import os
import sys

from . import aliexpress, common
from .ali_videos import BRANDS_RE, NEVER_RE

TRACKING_ID = "Blog"          # an existing tracking ID in the AliExpress portal (Tracking ID list)
AHEAD = 5                     # feeds kept ready for the next topics
PER_KEYWORD = 40
KEEP = 24                     # products kept per topic
MIN_RATE = 90.0               # positive feedback %, products without a rating yet are skipped

FINDS = os.path.join(common.ROOT, "sites", "finds")
TOPICS = os.path.join(FINDS, "content", "topics.json")
POSTS = os.path.join(FINDS, "content", "posts")
FEED = os.path.join(FINDS, "feed")


def _rate(v):
    try:
        return float(str(v).rstrip("%"))
    except ValueError:
        return 0.0


def _num(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def _rows(raw):
    out = []
    for p in raw:
        title = p.get("product_title") or ""
        if not (p.get("promotion_link") and p.get("product_main_image_url") and p.get("product_id")):
            continue
        if BRANDS_RE.search(title.lower()) or NEVER_RE.search(title.lower()):
            continue
        rate = _rate(p.get("evaluate_rate", ""))
        if rate < MIN_RATE:
            continue
        out.append({
            "id": str(p["product_id"]),
            "title": title,
            "image": p["product_main_image_url"],
            "link": p["promotion_link"],
            "price": str(p.get("target_sale_price") or p.get("sale_price") or ""),
            "original_price": str(p.get("target_original_price") or p.get("original_price") or ""),
            "currency": p.get("target_sale_price_currency") or p.get("sale_price_currency") or "USD",
            "discount": p.get("discount") or "",
            "positive_feedback": "{0:g}%".format(rate),
            "sold_recently": _num(p.get("lastest_volume")),
            "category": p.get("second_level_category_name") or p.get("first_level_category_name") or "",
            "shop": p.get("shop_name") or "",
        })
    return out


def fetch(topic):
    seen, products, errors = set(), [], []
    for kw in topic["keywords"]:
        try:
            data = aliexpress._hot_query(kw, TRACKING_ID, PER_KEYWORD, 1)
            raw = aliexpress._products(data)
        except aliexpress.AliError as e:
            errors.append("{0}: {1}".format(kw, e))
            continue
        for r in _rows(raw):
            if r["id"] not in seen:
                seen.add(r["id"])
                r["keyword"] = kw
                products.append(r)
    products.sort(key=lambda r: r["sold_recently"], reverse=True)
    return products[:KEEP], errors


def used_topics():
    used = set()
    if os.path.isdir(POSTS):
        for f in os.listdir(POSTS):
            if f.endswith(".json"):
                t = common.load_json(os.path.join(POSTS, f), {}).get("topic")
                if t:
                    used.add(t)
    return used


def main():
    refresh = "--refresh" in sys.argv
    if not aliexpress.enabled():
        print("no ALIEXPRESS_APP_KEY / SECRET; nothing fetched")
        return 1
    os.makedirs(FEED, exist_ok=True)
    topics = common.load_json(TOPICS, {"topics": []})["topics"]
    used = used_topics()
    today = datetime.date.today().isoformat()
    todo = []
    ready = 0
    for t in [t for t in topics if t["id"] not in used and not t.get("skip")]:
        if ready >= AHEAD:
            break
        old = common.load_json(os.path.join(FEED, t["id"] + ".json"), None)
        if old and len(old.get("products") or []) < 8 and not refresh:
            continue          # too few products passed the filters: the guide task skips this topic
        ready += 1
        stale = bool(old) and refresh and old.get("fetched", "") < (
            datetime.date.today() - datetime.timedelta(days=20)).isoformat()
        if not old or stale:
            todo.append(t)
    print("{0} topic(s) to fetch".format(len(todo)))
    for t in todo:
        products, errors = fetch(t)
        for e in errors:
            print("  [{0}] {1}".format(t["id"], e))
        common.save_json(os.path.join(FEED, t["id"] + ".json"), {
            "topic": t["id"], "question": t["question"], "fetched": today, "tracking_id": TRACKING_ID,
            "note": "From the AliExpress Affiliate API (hotproduct.query, ship to US, USD). Prices and sales "
                    "change; the site shows them with this date.",
            "products": products})
        print("  {0}: {1} products".format(t["id"], len(products)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
