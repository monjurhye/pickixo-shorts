"""Original visuals and link comments for the Pickixo Facebook Page.

Why (checked 2026-12-05): Facebook gives a Page's posts to non-followers mainly through Reels,
favours original visuals over stock or reused clips, and shows posts with an outside link in the
text to fewer people. So:
- page_shot(): a real phone-size screenshot of the pickixo.com page the post is about
  (headless Chrome), used as the reel background (slow scroll) and as the photo post's picture;
- the page link is NOT in the post; comment_links() adds it as the Page's first comment soon
  after the post goes live (run by the 8am Facebook run and by the 7pm / 11pm / 4am Shorts runs).
"""

import json
import os
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

from PIL import Image, ImageChops

from . import common

GRAPH = "https://graph.facebook.com/v21.0"
PHONE_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 "
            "(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1")
W, H = 1080, 1920


def _chrome():
    for c in (os.environ.get("CHROME_BIN"), shutil.which("google-chrome"), shutil.which("chromium"),
              shutil.which("chromium-browser"),
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
        if c and os.path.exists(c):
            return c
    return None


def page_shot(url, out_png, css_height=3000):
    """Phone-width (1080 px) screenshot of url, blank space at the bottom trimmed. Path or None."""
    chrome = _chrome()
    if not chrome:
        common.log("page shot: no Chrome on this machine")
        return None
    sep = "&" if "?" in url else "?"
    cmd = [chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
           "--force-device-scale-factor=2", "--window-size=540,{0}".format(css_height),
           "--user-agent=" + PHONE_UA, "--virtual-time-budget=8000",
           "--screenshot=" + os.path.abspath(out_png), url + sep + "utm_source=facebook"]
    try:
        subprocess.run(cmd, capture_output=True, timeout=90)
    except Exception as e:
        common.log("page shot failed: " + str(e)[:150])
        return None
    if not os.path.exists(out_png):
        common.log("page shot: Chrome made no file")
        return None
    img = Image.open(out_png).convert("RGB")
    if img.width != W:
        img = img.resize((W, round(img.height * W / img.width)))
    bg = Image.new("RGB", img.size, img.getpixel((img.width - 1, img.height - 1)))
    box = ImageChops.difference(img, bg).getbbox()
    if not box or box[3] < 400:
        common.log("page shot: page looks empty")
        return None
    img = img.crop((0, 0, W, min(img.height, box[3] + 60)))
    img.save(out_png)
    return out_png


def scroll_clips(png, work, n, seconds=10, speed=55):
    """n vertical clips that slowly scroll through different parts of the screenshot."""
    img = Image.open(png)
    if img.height < H:  # short page: centre it on its own background colour
        canvas = Image.new("RGB", (W, H), img.getpixel((0, img.height - 1)))
        canvas.paste(img, (0, 0))
        img = canvas
        png = os.path.join(work, "shot_padded.png")
        img.save(png)
    room = img.height - H
    out = []
    for i in range(max(1, n)):
        start = int(room * i / max(1, n)) if room > 0 else 0
        path = os.path.join(work, "page_%02d.mp4" % i)
        crop = "crop={0}:{1}:0:'min({2},{3}+t*{4})'".format(W, H, max(0, room), start, speed if room else 0)
        subprocess.run([common.ffmpeg_bin(), "-y", "-loglevel", "error", "-loop", "1", "-i", png,
                        "-vf", crop + ",fps=30,format=yuv420p", "-t", str(seconds),
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", path],
                       check=True, capture_output=True)
        out.append(path)
    return out


def photo_from_shot(png, out_jpg):
    """4:5 feed picture (1080x1350) from the top of the screenshot."""
    img = Image.open(png).convert("RGB")
    if img.height < 1350:
        canvas = Image.new("RGB", (W, 1350), img.getpixel((0, img.height - 1)))
        canvas.paste(img, (0, 0))
        img = canvas
    img.crop((0, 0, W, 1350)).save(out_jpg, quality=90)
    return out_jpg


def _graph(method, path, token, fields=None, files=None):
    fields = dict(fields or {}, access_token=token)
    if files:
        boundary = uuid.uuid4().hex
        body = b""
        for k, v in fields.items():
            body += ("--{0}\r\nContent-Disposition: form-data; name=\"{1}\"\r\n\r\n{2}\r\n"
                     .format(boundary, k, v)).encode("utf-8")
        for k, p in files.items():
            with open(p, "rb") as f:
                data = f.read()
            body += ("--{0}\r\nContent-Disposition: form-data; name=\"{1}\"; filename=\"{2}\"\r\n"
                     "Content-Type: image/jpeg\r\n\r\n".format(boundary, k, os.path.basename(p))).encode()
            body += data + b"\r\n"
        body += "--{0}--\r\n".format(boundary).encode()
        req = urllib.request.Request(GRAPH + path, data=body, method="POST",
                                     headers={"Content-Type": "multipart/form-data; boundary=" + boundary})
    elif method == "GET":
        req = urllib.request.Request(GRAPH + path + "?" + urllib.parse.urlencode(fields))
    else:
        req = urllib.request.Request(GRAPH + path, data=urllib.parse.urlencode(fields).encode(), method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise RuntimeError("graph {0} {1}: {2}".format(method, path.split("?")[0],
                                                       e.read().decode("utf-8", "ignore")[:300]))


def schedule_photo_file(target, jpg, caption, when):
    """Scheduled photo post from a local picture. Returns the id to comment on later."""
    d = _graph("POST", "/{0}/photos".format(target["page_id"]), target["token"],
               {"caption": caption, "published": "false",
                "scheduled_publish_time": str(int(when.timestamp()))}, files={"source": jpg})
    return d.get("post_id") or d.get("id", "")


def link_comment(url):
    return "🔗 " + url


def comment_links(target, items, now=None):
    """items: [{"id","when"(ISO UTC),"url"}]. Comment the link on every post that is live
    (from 1 minute after its time up to 3 days) and has no comment from the Page yet."""
    now = now or datetime.now(timezone.utc)
    done = 0
    for it in items:
        try:
            when = datetime.strptime(it["when"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        except (KeyError, ValueError):
            continue
        if not it.get("id") or not (when + timedelta(minutes=1) <= now <= when + timedelta(days=3)):
            continue
        try:
            got = _graph("GET", "/{0}/comments".format(it["id"]), target["token"],
                         {"fields": "from,message", "filter": "stream", "limit": 50})
            if any((c.get("from") or {}).get("id") == str(target["page_id"]) for c in got.get("data", [])):
                continue
        except Exception as e:  # not live yet or deleted: try again next run
            common.log("link comment: {0} not readable: {1}".format(it["id"], str(e)[:200]))
            continue
        try:
            _graph("POST", "/{0}/comments".format(it["id"]), target["token"],
                   {"message": link_comment(it["url"])})
            done += 1
            common.log("link comment added on {0}".format(it["id"]))
        except Exception as e:
            # The Page token may lack pages_manage_engagement (reconnect Facebook in /admin to
            # grant it). Until then, add the link to the end of the live post's own text instead.
            common.log("link comment failed on {0}: {1}".format(it["id"], str(e)[:200]))
            if _append_link(target, it):
                done += 1
    return done


def _append_link(target, it):
    """Put the link at the end of a live post's text (photo post: message, reel: description)."""
    for field in ("message", "description"):
        try:
            cur = _graph("GET", "/{0}".format(it["id"]), target["token"], {"fields": field}).get(field)
        except Exception:
            continue
        if cur is None:
            continue
        if it["url"] in cur:
            return False
        hints = ("👇 লিংক প্রথম কমেন্টে", "👇 Link in the first comment")
        hint = next((h for h in hints if h in cur), None)
        text = cur.replace(hint, link_comment(it["url"]), 1) if hint else \
            cur.rstrip() + "\n\n" + link_comment(it["url"])
        try:
            _graph("POST", "/{0}".format(it["id"]), target["token"], {field: text})
            common.log("link added to the post text of {0}".format(it["id"]))
            return True
        except Exception as e:
            common.log("link not added to {0}: {1}".format(it["id"], str(e)[:200]))
            return False
    return False
