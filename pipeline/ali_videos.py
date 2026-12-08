"""YouTube Shorts from AliExpress, for every channel with "source": "aliexpress" in
config/channels.json (ch01-ch21). Each channel's topic, search keywords and tracking ID are in
config/ali_videos.json -> "channels".

AliExpress best sellers that come with a seller video (product_video_url from the official
Affiliates API) -> the video's own sound and music are dropped -> our own free AI voiceover
(Kokoro) + on-screen feature cards are added (render.build) -> uploaded with the affiliate link.
Products that name a real brand (or look like replicas), and product types we never promote
(food, medicine, cosmetics, infant sleep and other safety-critical items), are skipped.

run_daily calls run_channel() for these channels, so they share its report and dashboard switch.

  python -m pipeline.ali_videos --channel ch01 --no-upload  # make one (test), nothing recorded
"""

import os
import re
import shutil
import subprocess
import sys
import urllib.request

from . import aliexpress, common, content, render, tts, youtube

CONFIG = os.path.join(common.CONFIG_DIR, "ali_videos.json")
STATE = os.path.join(common.DATA_DIR, "ali_videos.json")

# real brands (incl. the ones replicas copy, and licensed characters) and replica words:
# never promoted. A product that merely says "for iPhone" is skipped too: safer than guessing.
BRANDS_RE = re.compile(
    r"\b(rolex|omega|cartier|patek|audemars|hublot|breitling|tag ?heuer|tudor|longines|tissot|"
    r"seiko|seagull|citizen|casio|g-?shock|orient|bulova|fossil|michael kors|armani|hugo boss|"
    r"tommy|guess|daniel wellington|swatch|invicta|movado|rado|panerai|iwc|zenith|chopard|"
    r"richard mille|vacheron|jaeger|apple|iphone|ipad|airpods?|iwatch|samsung|galaxy|huawei|"
    r"xiaomi|garmin|amazfit|fitbit|disney|marvel|pixar|pokemon|pok[eé]mon|hello kitty|sanrio|"
    r"barbie|lego|nintendo|playstation|ps5|xbox|nike|adidas|puma|gucci|louis vuitton|chanel|"
    r"dior|prada|stanley|yeti|dyson|kitchenaid|nespresso|keurig|starbucks|tesla|bmw|"
    r"mercedes|toyota|honda|harry potter|star wars|minecraft|roblox|replica|aaa|1:1|homage|"
    r"copy)\b", re.I)
# product types never promoted from AliExpress (no safety or ingredient checks we can trust)
NEVER_RE = re.compile(
    r"\b(food|snack|tea bags?|coffee beans?|capsules?|supplements?|vitamins?|medicine|"
    r"medical|cream|serum|lotion|ointment|cosmetic|lipstick|foundation|eyelash glue|tattoo ink|"
    r"pet food|treats|e-?cig|vape|knife|knives|blade|dagger|weapon|taser|stun|pepper spray|"
    r"crib|bassinet|sleep positioner|baby pillow|infant sleep|teether|teething|pacifier|"
    r"baby bottle|nipple|car seat|baby walker|magnets?|button batter(y|ies)|lithium|"
    r"power bank|charger|heater|space heater|candle|sex|adult)\b", re.I)
BANNED = ("today only", "limited time", "selling out", "flash sale", "guaranteed", "lowest price",
          "free shipping", "% off", "best watch ever", "safe for", "non-toxic", "bpa free", "certified")
PRICE_RE = re.compile(r"[$€£]\s?\d|\d+\s?(usd|dollars)", re.I)

SCHEMA = {
    "type": "object",
    "properties": {
        "ok": {"type": "boolean"},
        "title": {"type": "string"},
        "hook": {"type": "string"},
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"name": {"type": "string"}, "benefit": {"type": "string"}},
                "required": ["name", "benefit"],
                "additionalProperties": False,
            },
        },
        "cta": {"type": "string"},
        "description": {"type": "string"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["ok", "title", "hook", "items", "cta", "description", "hashtags"],
    "additionalProperties": False,
}

SYSTEM = """You write a 20-30 second YouTube Short voiceover for a product-finds channel
("{name}", US viewers) about {topic}. The video shows the seller's own product footage
with its sound removed; your text is spoken by an AI voice and shown on screen.
Given one AliExpress product's raw title and category, write:
- ok: false if the product names or imitates a real brand or character (Apple, Disney,
  LEGO...), looks like a replica/knock-off, does not fit {topic}, is food, medicine,
  a cosmetic or supplement, is a weapon or blade, is for infant sleep or feeding, or the
  title is too unclear to describe honestly; otherwise true.
- title: YouTube title <= 70 characters, natural, says what the product is (no brand names,
  no ALL CAPS, at most one emoji).
- hook: one spoken sentence <= 12 words that makes a viewer keep watching.
- items: exactly 3 features. name <= 4 words, benefit <= 10 words. ONLY features that the
  title itself states (e.g. "foldable", "stainless steel", "magnetic", "LED"); never invent
  sizes, capacities, materials, battery life or specs. The benefit only explains the feature
  in plain words; it adds no new claim (no safety, health, durability or certification claims).
- cta: short spoken line, e.g. "Check the link in the description".
- description: 1-2 plain sentences about the product for the YouTube description.
- hashtags: 3-5 lowercase, no '#'.
Rules: never say a price, discount or shipping time; no fake urgency; never claim you
personally tested, owned or reviewed it; no superlatives you cannot know ("best", "#1")."""


def load_cfg():
    return common.load_json(CONFIG, {})


def checks(s, raw_title):
    issues = []
    blob = " ".join([s["title"], s["hook"], s["cta"], s["description"]] +
                    [i["name"] + " " + i["benefit"] for i in s["items"]]).lower()
    issues += ["banned phrase " + b for b in BANNED if b in blob]
    m = BRANDS_RE.search(blob + " " + raw_title.lower())
    if m:
        issues.append("brand or replica: " + m.group(0))
    m = NEVER_RE.search(blob + " " + raw_title.lower())
    if m:
        issues.append("product type not promoted: " + m.group(0))
    if PRICE_RE.search(blob):
        issues.append("price mentioned")
    if not s.get("ok"):
        issues.append("writer flagged product")
    if len(s["items"]) < 2:
        issues.append("too few features")
    return issues


def profile(cfg, ch_id):
    """This channel's settings: the shared defaults, overridden by channels.<id>."""
    prof = {k: v for k, v in cfg.items() if k != "channels"}
    prof.update((cfg.get("channels") or {}).get(ch_id) or {})
    return prof


def _kw_index(st, ch_id):
    ki = st.get("keyword_index")
    if not isinstance(ki, dict):  # older state: one number, used only by ch21
        ki = {"ch21": int(ki or 0)}
        st["keyword_index"] = ki
    return ki


PAGE_SIZE = 40


def _page_index(st, ch_id):
    """The search page each keyword of this channel goes on from: {keyword: page number}."""
    pi = st.get("page_index")
    if not isinstance(pi, dict):
        pi = st["page_index"] = {}
    return pi.setdefault(ch_id, {})


def _usable(p, done, min_rate):
    rate = float(str(p.get("rating") or "0").rstrip("%") or 0)
    return (p["video"] and p["id"] not in done and not BRANDS_RE.search(p["title"])
            and not NEVER_RE.search(p["title"]) and (rate == 0 or rate >= min_rate))


def pick_products(prof, st, ch_id, want):
    """Best sellers with a seller video, not posted on any channel before, no brand in the title.

    Every result page of a keyword is searched, not only page 1: a keyword goes on from the page
    where the last run stopped, and after its last page it starts again at page 1, so new best
    sellers come round too. max_search_calls_per_run caps the AliExpress searches per channel per
    run (a run must finish inside the workflow's time limit); the next run carries on from there."""
    done = set(st.get("posted", {}))
    kws = prof.get("keywords") or []
    ki = _kw_index(st, ch_id)
    pages = _page_index(st, ch_id)
    start = int(ki.get(ch_id, 0))
    min_rate = float(prof.get("min_rating_percent", 90))
    budget = max(1, int(prof.get("max_search_calls_per_run", 30)))
    tracking = prof.get("tracking_id") or "YTWatch"
    out, calls = [], 0
    for n in range(len(kws)):
        if calls >= budget:
            break
        kw = kws[(start + n) % len(kws)]
        ki[ch_id] = (start + n + 1) % len(kws)
        page = max(1, int(pages.get(kw) or 1))
        last_ids = None
        while calls < budget:
            calls += 1
            try:
                prods, sent, total = aliexpress.hot_products_page(kw, tracking, PAGE_SIZE, page)
            except aliexpress.AliError as e:
                common.log("[{0}] aliexpress {1} page {2}: {3}".format(ch_id, kw, page, e))
                if page > 1:  # some answers past the last page are errors: start over next time
                    pages[kw] = 1
                break
            ids = [p["id"] for p in prods]
            if sent == 0 or (ids and ids == last_ids):  # past the last page
                pages[kw] = 1
                break
            last_ids = ids
            pick = next((p for p in prods if _usable(p, done, min_rate)), None)
            if pick:
                out.append(dict(pick, keyword=kw))
                done.add(pick["id"])
                pages[kw] = page  # this page may still hold more for a later run
                break  # one per keyword: variety
            if sent < PAGE_SIZE or (total and page >= total):  # that was the last page
                pages[kw] = 1
                break
            page += 1
            pages[kw] = page
        if len(out) >= want:
            break
    if calls >= budget:
        common.log("[{0}] search limit reached ({1} AliExpress searches); next run goes on".format(
            ch_id, budget))
    return out


def download(url, path, max_mb):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 pickixo-videos/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
        total = 0
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            total += len(chunk)
            if total > max_mb * (1 << 20):
                raise RuntimeError("video larger than {0} MB".format(max_mb))
            f.write(chunk)
    if os.path.getsize(path) < 50_000:
        raise RuntimeError("video too small / not a video")
    return path


def segments(src, n, work):
    """Cut the seller video (sound dropped) into n consecutive pieces, one per scene,
    so every scene shows a different part of the product."""
    ff = common.ffmpeg_bin()
    total = tts.duration(src)
    if total < 2:
        raise RuntimeError("seller video too short ({0:.1f}s)".format(total))
    step = total / n
    out = []
    for i in range(n):
        p = os.path.join(work, "seg_%02d.mp4" % i)
        subprocess.run([ff, "-y", "-loglevel", "error", "-ss", "{0:.2f}".format(i * step), "-i", src,
                        "-t", "{0:.2f}".format(max(step, 1.0)), "-an", "-c:v", "libx264",
                        "-preset", "veryfast", "-crf", "21", p], check=True)
        out.append(p)
    return out


def make_one(p, prof, ch_id, name, settings, upload, idx):
    raw = p["title"]
    system = SYSTEM.replace("{name}", name).replace("{topic}", prof.get("topic") or "useful products")
    s = content._call_json(system, "Product title: {0}\nCategory: {1}".format(raw, p.get("category", "")),
                           SCHEMA, settings, 2000)
    s["items"] = s["items"][:3]
    issues = checks(s, raw)
    if issues:
        return {"id": p["id"], "status": "skipped", "note": "; ".join(issues)[:200]}
    work = os.path.join(common.WORK_DIR, "ali-" + p["id"])
    os.makedirs(work, exist_ok=True)
    try:
        src = download(p["video"], os.path.join(work, "seller.mp4"), int(prof.get("max_video_mb", 60)))
        script = {"hook": s["hook"], "items": s["items"], "cta": s["cta"],
                  "cta_badge": "Link in Description", "cta_voice_extra": ""}
        clips = segments(src, len(script["items"]) + 2, work)
        rcfg = dict(settings, music_off=True)  # the seller's sound is already gone; voice only
        voices = tts.voice_scenes(script, tts.voice_for(idx + 5, rcfg), work, rcfg) \
            if rcfg.get("tts_enabled", True) else None
        out = os.path.join(work, "short.mp4")
        render.build(script, 20 + idx, clips, out, rcfg, name, voice_files=voices)
        desc = ("{0}\n\n🛒 See it on AliExpress (affiliate link): {1}\n\n"
                "#ad As an affiliate I may earn a commission if you buy through this link.\n"
                "Footage: the seller's product video (sound removed). Voice: AI-generated.\n\n{2}").format(
            s["description"].strip(), p["link"],
            " ".join("#" + h.strip("#") for h in s["hashtags"][:5] + ["shorts"]))
        if not upload:
            keep = os.path.join(common.WORK_DIR, "ali-test-{0}-{1}.mp4".format(ch_id, p["id"]))
            shutil.copy(out, keep)
            return {"id": p["id"], "status": "built", "note": s["title"], "file": keep}
        vid = youtube.upload(ch_id, out, s["title"], desc,
                             s["hashtags"] + list(prof.get("tags") or []) + ["shorts"],
                             dict(settings, youtube_category_id="26"))
        return {"id": p["id"], "status": "uploaded", "note": s["title"], "youtube_id": vid}
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run_channel(ch, idx, upload=True):
    """Make this run's videos for one AliExpress channel. Returns report rows (run_daily's
    format). The caller has already checked the dashboard switch for this channel."""
    ch_id = ch["id"]
    name = ch.get("name") or ch_id
    row = {"channel": name, "ch_id": ch_id, "niche": ch.get("niche", ""), "status": "", "note": ""}
    cfg, settings = load_cfg(), common.settings()
    prof = profile(cfg, ch_id)
    if not cfg.get("enabled", True):
        return [dict(row, status="skipped", note="AliExpress videos off in config/ali_videos.json")]
    if not aliexpress.enabled():
        return [dict(row, status="error", note="no ALIEXPRESS_APP_KEY / SECRET")]
    if not prof.get("keywords"):
        return [dict(row, status="error", note="no keywords for {0} in config/ali_videos.json".format(ch_id))]
    st = common.load_json(STATE, {"posted": {}, "keyword_index": {}})
    want = max(1, int(prof.get("videos_per_run", 1)))
    made, rows, last = 0, [], None
    for p in pick_products(prof, st, ch_id, want * 4):  # spares for skipped ones
        if made >= want:
            break
        try:
            r = make_one(p, prof, ch_id, name, settings, upload, idx)
        except youtube.UploadError as e:
            common.log("[{0}] ali video upload error: {1}".format(ch_id, str(e)[:200]))
            rows.append(dict(row, status="upload error", note=str(e)[:200]))
            break
        except Exception as e:
            r = {"id": p["id"], "status": "error", "note": str(e)[:200]}
        common.log("[{0}] ali video [{1}] {2}: {3}".format(ch_id, p["id"], r["status"], r.get("note", "")))
        last = r
        if r["status"] in ("uploaded", "built"):
            made += 1
            rows.append(dict(row, status=r["status"], video_id=r.get("youtube_id", ""),
                             note=r.get("note", "") + ("" if upload else " | not uploaded (--no-upload)")))
        if upload and r["status"] in ("uploaded", "skipped"):
            st["posted"][p["id"]] = {"date": common.today_utc(), "channel": ch_id, "status": r["status"],
                                     "title": r.get("note", "")[:100], "youtube_id": r.get("youtube_id", ""),
                                     "keyword": p["keyword"]}
    if upload:
        common.save_json(STATE, st)
    if not rows:
        note = "no suitable AliExpress product with a seller video"
        if last:
            note += "; last: " + last.get("note", "")[:150]
        rows.append(dict(row, status="skipped", note=note))
    return rows


def main():
    """Manual test: python -m pipeline.ali_videos --channel ch01 [--no-upload]"""
    upload = "--no-upload" not in sys.argv
    want = sys.argv[sys.argv.index("--channel") + 1] if "--channel" in sys.argv else "ch21"
    chans = common.channels()
    for idx, ch in enumerate(chans):
        if ch["id"] == want:
            for r in run_channel(ch, idx, upload):
                common.log("{0}: {1} {2}".format(r["ch_id"], r["status"], r.get("note", "")))
            return
    common.log("no channel " + want)


if __name__ == "__main__":
    main()
