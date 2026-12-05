"""Daily Facebook posts for the Pickixo brand Page (config/facebook.json), fully automatic.

Every post is about one real pickixo.com page, taken from https://pickixo.com/llms.txt (the
site builds that list from its own app pages). What gets a Page seen now (fb_page.py): Reels
(shown to non-followers), original visuals, and no outside link in the post text. So reels are
rendered over a slow scroll of the real page (AI voice + on-screen steps, same engine as the
Shorts), photo posts show a screenshot of the page, and the link goes in the Page's first
comment once the post is live (comment_links, run again by the Shorts runs).
Times are Bangladesh time (config "schedule_bd"). Everything is also shown in the dashboard.
Pages used in the last days are remembered in data/fb_posts.json so posts don't repeat."""

import json
import os
import urllib.error
import urllib.parse
import urllib.request
import shutil

from datetime import datetime, timedelta, timezone

from . import buffer, common, content, dashboard, facebook, fb_page, pexels, render, tts

import re

STATE = os.path.join(common.DATA_DIR, "fb_posts.json")
LINK_RE = re.compile(r"^- \[([^\]]+)\]\((https://pickixo\.com[^)]*)\):\s*(.+)$")


SCHEMA = {
    "type": "object",
    "properties": {
        "posts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string", "enum": ["reel", "photo_or_carousel", "engagement"]},
                    "time_et": {"type": "string"},
                    "page_url": {"type": "string"},
                    "pillar": {"type": "string"},
                    "title": {"type": "string"},
                    "hook": {"type": "string"},
                    "script": {"type": "string"},
                    "visuals": {"type": "string"},
                    "caption": {"type": "string"},
                    "hashtags": {"type": "array", "items": {"type": "string"}},
                    "steps": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {"title": {"type": "string"}, "detail": {"type": "string"}},
                            "required": ["title", "detail"],
                            "additionalProperties": False,
                        },
                    },
                    "stock_queries": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["type", "time_et", "page_url", "pillar", "title", "hook", "script", "visuals", "caption",
                             "hashtags", "steps", "stock_queries"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["posts"],
    "additionalProperties": False,
}

SYSTEM = """You plan original Facebook posts for the Pickixo brand Page. {niche}.
Audience: {audience}. Content pillars: {pillars}.
Make today's posts: {reels} reels, {photos} photo or carousel posts, {eng} engagement posts,
one post per time slot (Bangladesh time): {times}. Put the time in time_et exactly as given.
Every post is about ONE page from the list below; put its URL, exactly as listed, in page_url.
Use a different page for every post, rotate the pillars, and do not use these recently used
pages: {recent}. Never invent an app, a feature, a price, a rating or a download count: say only
what the page's description says, in your own words. It is {date}; tie a post to the season or
a date (exams, Eid, the new school year, winter, pay day) only when it really fits.

Pages (name, URL, what the page says):
{pages}

Language: write in Bangla when the page is made for Bangladesh (Bangla apps, সহজ প্রাথমিক,
salary or banking pages), in English for the iOS apps and other English pages. A reel is
ALWAYS in English (the AI voice speaks English only), so pick an English page for reels, or
explain a Bangladesh app in simple English.

For each post:
- title: internal name. hook: the first line / first 2 seconds, under 9 words, the problem the
  viewer has (no clickbait lies); a reel lives or dies on it.
- script: for reels a 20-35 second voiceover, step by step, practical and specific; for photo/
  carousel the slide texts (Slide 1: ..., Slide 2: ...); for engagement a short question post.
- visuals: what the picture shows. Photo posts and reels show a real screenshot of the page
  itself, so describe the scene only for a fallback stock photo (no brands, no faces).
- caption: 1-3 short lines that give a real, useful tip on their own, then a question people
  can answer in a word or two. Do NOT put a link or a URL in it: the link goes in the first
  comment automatically.
- hashtags: 3-5, lowercase, no '#'; include pickixo.
- steps: for reels 3-5 steps shown on screen and spoken (title <= 5 words, detail <= 10 words,
  plain and specific); for other posts an empty list.
- stock_queries: for reels 3-4 short phrases for stock footage that fits (scenes, not
  brands or faces); for other posts an empty list.
Rules: true and practical, no guarantees, no fake stories or reviews. Bangladesh pages are not
official government, railway or bank apps; never say or suggest they are."""


def make_and_schedule_reel(p, idx, when, target, fbcfg=None):
    """Render a vertical reel for post p and schedule it on the Page."""
    fbcfg = fbcfg or {}
    cfg = dict(common.settings(), seconds_hook=3.0, seconds_per_item=4.0, seconds_cta=3.0)
    steps = [s for s in p.get("steps", []) if s.get("title")][:5]
    if len(steps) < 2:
        raise RuntimeError("reel has too few steps")
    script = {"hook": p["hook"][:80], "cta": fbcfg.get("reel_cta", "Follow Pickixo for useful apps"),
              "cta_badge": "Link in the comments", "cta_voice_extra": "", "steps_voice": True,
              "items": [{"name": s["title"][:40], "benefit": s["detail"][:80]} for s in steps]}
    work = os.path.join(common.WORK_DIR, "fb-reel-{0}".format(idx))
    os.makedirs(work, exist_ok=True)
    try:
        clips, key = [], common.secret("PEXELS_API_KEY")
        stock = False
        try:
            shot = fb_page.page_shot(p["page_url"], os.path.join(work, "shot.png"))
            if shot:
                clips = fb_page.scroll_clips(shot, work, len(steps) + 2)
        except Exception as e:
            common.log("reel page clips failed: " + str(e)[:150])
        if not clips and key:
            stock = True
            queries = list(p.get("stock_queries", [])) + [p.get("pillar", "")[:40], "using smartphone"]
            for c in pexels.find_clips(queries, 3, [], key):
                try:
                    clips.append(pexels.download(c, work))
                except Exception as e:
                    common.log("reel clip download failed: " + str(e)[:100])
        voices = None
        if cfg.get("tts_enabled", True):
            voices = tts.voice_scenes(script, tts.voice_for(idx, cfg), work, cfg)
        out = os.path.join(work, "reel.mp4")
        render.build(script, idx + 3, clips, out, cfg, fbcfg.get("brand", "Pickixo"), voice_files=voices)
        desc = "{0}\n\n{1}\n\n{2}\n\n{3}\n{4}".format(
            p["hook"].strip(), p["caption"].strip(), link_hint(p["caption"]),
            " ".join("#" + h.strip("#") for h in p["hashtags"][:5]),
            "Voice: AI-generated" + (" · Stock footage: Pexels" if stock else ""))
        vid = facebook.upload_reel(target["page_id"], target["token"], out, desc, when)
        common.log("reel scheduled: {0} at {1}".format(vid, when.isoformat()))
        return vid
    finally:
        shutil.rmtree(work, ignore_errors=True)


def site_pages(url):
    """[(name, url, description)] from pickixo.com/llms.txt; [] if it can't be read."""
    req = urllib.request.Request(url, headers={"User-Agent": "pickixo-fb/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            text = r.read().decode("utf-8")
    except Exception as e:
        common.log("facebook: page list not readable: " + str(e)[:150])
        return []
    out = []
    for line in text.splitlines():
        m = LINK_RE.match(line.strip())
        if m:
            out.append((m.group(1), m.group(2), m.group(3)[:300]))
    return out


def bd_to_utc(date, time_bd):
    """'8:30 PM' Bangladesh time (UTC+6, no daylight saving) on date -> aware UTC datetime."""
    t = datetime.strptime(time_bd.strip().upper(), "%I:%M %p")
    d = datetime.strptime(date, "%Y-%m-%d").replace(hour=t.hour, minute=t.minute)
    return (d - timedelta(hours=6)).replace(tzinfo=timezone.utc)


def slot_utc(cfg, date, slot):
    return bd_to_utc(date, slot) if cfg.get("schedule_bd") else facebook.et_to_utc(date, slot)


def link_hint(text):
    """'link in the first comment' line, in Bangla when the post is in Bangla."""
    if re.search("[\u0980-\u09FF]", text or ""):
        return "👇 লিংক প্রথম কমেন্টে"
    return "👇 Link in the first comment"


def assign_slots(posts, times):
    """Photo/question posts get the first (morning) slot, reels the evening slots, where
    people in Bangladesh watch the most. Keeps the AI's order inside each kind."""
    order = {"photo_or_carousel": 0, "engagement": 0, "reel": 1}
    posts = sorted(posts, key=lambda p: order.get(p["type"], 0))
    for p, t in zip(posts, times):
        p["time_et"] = t
    return posts


def run_link_comments(st, target=None):
    """Add the page link as the first comment on our live posts (see fb_page)."""
    items = st.get("links", [])
    if not items:
        return 0
    try:
        target = target or dashboard.fb_token()
    except Exception as e:
        common.log("link comments: no page token: " + str(e)[:150])
        return 0
    return fb_page.comment_links(target, items)


def main(test_reel=False):
    cfg = common.load_json(common.os.path.join(common.CONFIG_DIR, "facebook.json"), {})
    now = datetime.now(timezone.utc)
    pages = site_pages(cfg.get("source", "https://pickixo.com/llms.txt"))
    if not pages:
        common.log("facebook: no pickixo.com pages to post about, nothing made")
        return
    urls = {u for _, u, _ in pages}
    st = common.load_json(STATE, {"recent": []})
    if dashboard.enabled():
        run_link_comments(st)
    recent = [r["url"] for r in st.get("recent", [])][-12:]
    times = cfg.get("schedule_bd") or cfg.get("schedule_us_et", [])
    sysmsg = SYSTEM.format(niche=cfg.get("niche"), audience=cfg.get("audience"),
                           pillars="; ".join(cfg.get("pillars", [])),
                           reels=cfg["per_day"]["reels"], photos=cfg["per_day"]["photo_or_carousel"],
                           eng=cfg["per_day"]["engagement"], times=", ".join(times),
                           recent=", ".join(recent) or "none",
                           pages="\n".join("- {0} | {1} | {2}".format(n, u, d) for n, u, d in pages),
                           date=now.strftime("%B %d, %Y"))
    res = content._call_json(sysmsg, "Write today's posts.", SCHEMA, common.settings(), 12000)
    posts = [p for p in res.get("posts", []) if p.get("page_url") in urls][:sum(cfg["per_day"].values())]
    posts = assign_slots(posts, times)
    if test_reel:  # one real reel only, at the evening slot, no other posts, no dashboard update
        reels = [p for p in posts if p["type"] == "reel"]
        if not reels:
            raise SystemExit("no reel in the plan")
        p = reels[0]
        when = slot_utc(cfg, now.strftime("%Y-%m-%d"), (times or ["8:30 PM"])[-1])
        if when < now + timedelta(minutes=20):
            when += timedelta(days=1)
        target = dashboard.fb_token() if dashboard.enabled() else {
            "page_id": common.secret("FB_PAGE_ID"), "token": common.secret("FB_PAGE_TOKEN")}
        print("test reel:", p["title"], "|", when.isoformat(), "| page", target.get("name", target["page_id"]))
        make_and_schedule_reel(p, 0, when, target, cfg)
        return
    date = now.strftime("%Y-%m-%d")
    # Post route: the Graph API if FB secrets exist, otherwise the Facebook Page connected in Buffer.
    via, bch = "", None
    if cfg.get("autopost", True):
        if dashboard.enabled() and dashboard.fb_state().get("connected"):
            via = "dashboard"
        elif facebook.enabled():
            via = "graph"
        elif buffer.enabled():
            try:
                bch = buffer.find_channel("facebook")
                via = "buffer" if bch else ""
            except buffer.BufferError as e:
                common.log("buffer: " + str(e))
    auto = bool(via)
    reel_target = None
    if auto and cfg.get("auto_reels", True):
        try:
            reel_target = dashboard.fb_token() if via == "dashboard" else (
                {"page_id": common.secret("FB_PAGE_ID"), "token": common.secret("FB_PAGE_TOKEN")} if via == "graph" else None)
        except Exception as e:
            common.log("reels: no page token: " + str(e)[:150])
    links = []
    for idx, p in enumerate(posts):
        p["status"] = "idea"
        if not auto:
            continue
        if p["type"] == "reel":
            if not reel_target:
                p["status"] = "reel: not posted (needs the Page connected in the dashboard)"
                continue
            try:
                when = slot_utc(cfg, date, p["time_et"])
                if when < now + timedelta(minutes=20):
                    when += timedelta(days=1)
                vid = make_and_schedule_reel(p, idx, when, reel_target, cfg)
                links.append({"id": vid, "when": when.strftime("%Y-%m-%dT%H:%M:%SZ"), "url": p["page_url"]})
                p["status"] = "scheduled " + p["time_et"] + " BD (reel)"
            except Exception as e:
                p["status"] = "error: reel " + str(e)[:150]
            continue
        try:
            when = slot_utc(cfg, date, p["time_et"])
            if when < now + timedelta(minutes=20):
                when += timedelta(days=1)
            msg = p["caption"].strip() + "\n\n" + link_hint(p["caption"]) + "\n\n" + \
                " ".join("#" + h.strip("#") for h in p["hashtags"][:5])
            stamp = when.strftime("%Y-%m-%dT%H:%M:%SZ")
            if p["type"] == "photo_or_carousel" and reel_target:  # real screenshot of the page
                work = os.path.join(common.WORK_DIR, "fb-photo-{0}".format(idx))
                os.makedirs(work, exist_ok=True)
                try:
                    shot = fb_page.page_shot(p["page_url"], os.path.join(work, "shot.png"))
                    if shot:
                        jpg = fb_page.photo_from_shot(shot, os.path.join(work, "post.jpg"))
                        pid = fb_page.schedule_photo_file(reel_target, jpg, p["hook"].strip() + "\n\n" + msg, when)
                        links.append({"id": pid, "when": stamp, "url": p["page_url"]})
                        p["status"] = "scheduled " + p["time_et"] + " BD (page screenshot)"
                        continue
                except Exception as e:
                    common.log("screenshot photo failed, using a stock photo: " + str(e)[:200])
                finally:
                    shutil.rmtree(work, ignore_errors=True)
            img = ""
            if p["type"] == "photo_or_carousel":
                img = facebook.pexels_photo(p["visuals"][:80]) or facebook.pexels_photo(p["pillar"][:60])
                if not img:
                    raise facebook.FBError("no photo found")
            msg = p["hook"].strip() + "\n\n" + msg
            if via == "dashboard":
                r = dashboard.fb_post(msg, img, int(when.timestamp()))
                links.append({"id": r.get("id", ""), "when": stamp, "url": p["page_url"]})
            elif via == "graph":
                r = facebook.schedule_photo(msg, img, when) if img else facebook.schedule_text(msg, when)
                links.append({"id": r.get("post_id") or r.get("id", ""), "when": stamp, "url": p["page_url"]})
            else:
                buffer.create_post(bch[1], msg, img, when.strftime("%Y-%m-%dT%H:%M:%S.000Z"))
            p["status"] = "scheduled " + p["time_et"] + " BD (" + via + ")"
        except Exception as e:
            p["status"] = "error: " + str(e)[:150]
    if auto:
        for p in posts:
            if str(p.get("status", "")).startswith("scheduled"):
                st.setdefault("recent", []).append({"date": date, "url": p["page_url"]})
        st["recent"] = st.get("recent", [])[-40:]
        cutoff = (now - timedelta(days=4)).strftime("%Y-%m-%dT%H:%M:%SZ")
        st["links"] = [x for x in st.get("links", []) if x.get("when", "") >= cutoff] + \
            [x for x in links if x.get("id")]
        common.save_json(STATE, st)
    payload = {"date": date, "created": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "posts": posts,
               "autopost": bool(auto)}
    if dashboard.enabled():
        dashboard.fb_report(payload)
    common.log("facebook ideas: {0}".format(len(payload["posts"])))


if __name__ == "__main__":
    import sys
    if "--comments" in sys.argv:  # quick pass from the Shorts runs: link comments only
        if dashboard.enabled():
            print("link comments added:", run_link_comments(common.load_json(STATE, {})))
    elif "--check" in sys.argv:
        if facebook.enabled():
            print(facebook.check())
        print("dashboard facebook:", dashboard.fb_state() if dashboard.enabled() else "no PIPELINE_KEY")
        if dashboard.enabled():  # read-only: what Facebook really holds for the active Page
            t = dashboard.fb_token()
            for edge, fields in (("published_posts", "created_time,message,is_published"),
                                 ("scheduled_posts", "scheduled_publish_time,message"),
                                 ("video_reels", "created_time,description,status")):
                url = "{0}/{1}/{2}?fields={3}&limit=12&access_token={4}".format(
                    facebook.GRAPH, t["page_id"], edge, fields, urllib.parse.quote(t["token"]))
                try:
                    with urllib.request.urlopen(url, timeout=30) as r:
                        rows = json.loads(r.read().decode()).get("data", [])
                except urllib.error.HTTPError as e:
                    print(edge, "ERROR", e.code, e.read().decode("utf-8", "ignore")[:300])
                    continue
                print("==", edge, len(rows))
                for x in rows:
                    print("  ", x.get("created_time") or x.get("scheduled_publish_time"), "|",
                          json.dumps(x.get("status", "")), "|", (x.get("message") or x.get("description") or "")[:60].replace("\n", " "))
        print("buffer facebook channel:", buffer.find_channel("facebook") if buffer.enabled() else "no BUFFER_API_KEY")
    else:
        main(test_reel="--test-reel" in sys.argv)
