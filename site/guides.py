"""Buying guides on shop.pickixo.com (/guides/): one post a day, written by Claude from a
scheduled task (no API). Posts are JSON in data/shop_guides/posts/; site/GUIDES.md has the rules.

    python3 site/guides.py            check every post (run before every commit)

build.py calls render_all(): a post that breaks a rule is left out of the site (and the
reason printed), so one bad file never takes the whole shop offline."""

import glob
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POSTS_DIR = os.path.join(ROOT, "data", "shop_guides", "posts")
e = html.escape

DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ASIN = re.compile(r"^[A-Z0-9]{10}$")
BLOCKS = {"p", "h2", "h3", "list", "steps", "note", "table"}
MD_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
# Amazon's operating agreement: no prices and no star ratings unless they come from the
# Product Advertising API, which this site does not use.
PRICE = re.compile(r"(?:[$€£]\s?\d)|(?:\d\s?(?:USD|dollars?)\b)", re.I)
RATING = re.compile(r"(?:\d(?:\.\d)?\s*(?:out of 5|/\s?5\b|stars?\b))|★", re.I)
SITE_LINK = re.compile(r"^(/[a-z0-9/-]*|https://(shop\.)?pickixo\.com(/[^\s]*)?)$")


def store_tag():
    with open(os.path.join(ROOT, "config", "settings.json"), encoding="utf-8") as f:
        return json.load(f)["store_tag"]


def amazon_link(k):
    """A pick with a confirmed ASIN links to the product page; otherwise to an Amazon search
    for its exact brand + model (still tagged: a purchase within 24 hours counts)."""
    from urllib.parse import quote_plus
    if k.get("asin"):
        return "https://www.amazon.com/dp/{0}?tag={1}".format(k["asin"], store_tag())
    return "https://www.amazon.com/s?k={0}&tag={1}".format(quote_plus(k["search"]), store_tag())


def _block_text(b):
    if b.get("type") in ("list", "steps"):
        return " ".join(b.get("items") or [])
    if b.get("type") == "table":
        return " ".join([b.get("caption", "")] + list(b.get("head") or []) + [c for r in b.get("rows") or [] for c in r])
    return b.get("text") or ""


def _words(t):
    return len(MD_LINK.sub(r"\1", t).split())


def check_post(p, fname):
    """List of problems with one post (empty = good)."""
    bad = []
    need = [k for k in ("slug", "title", "description", "published", "updated", "lead")
            if not isinstance(p.get(k), str) or not p[k].strip()]
    if need:
        return ["missing " + ", ".join(need)]
    if not SLUG.match(p["slug"]):
        bad.append('slug "{0}": lowercase a-z, 0-9 and hyphens'.format(p["slug"]))
    if fname != "{0}-{1}.json".format(p["published"], p["slug"]):
        bad.append("file must be named {0}-{1}.json".format(p["published"], p["slug"]))
    if not DATE.match(p["published"]) or not DATE.match(p["updated"]) or p["updated"] < p["published"]:
        bad.append("dates must be YYYY-MM-DD and updated >= published")
    if len(p["title"]) > 75:
        bad.append("title over 75 characters")
    if not 70 <= len(p["description"]) <= 170:
        bad.append("description must be 70-170 characters (is {0})".format(len(p["description"])))

    picks = p.get("picks")
    total = _words(p["lead"])
    texts = [p["title"], p["description"], p["lead"]]
    if not isinstance(picks, list) or not 3 <= len(picks) <= 8:
        bad.append("needs 3-8 picks")
        picks = []
    seen = set()
    for i, k in enumerate(picks, 1):
        for f in ("name", "why", "bestFor", "notFor", "checked"):
            if not isinstance(k.get(f), str) or not k[f].strip():
                bad.append("pick {0}: missing {1}".format(i, f))
        a = k.get("asin", "")
        if a:
            if not ASIN.match(a):
                bad.append("pick {0}: asin {1!r} is not 10 capital letters/digits".format(i, a))
            if not str(k.get("seen", "")).startswith("https://"):
                bad.append("pick {0}: with an asin, 'seen' must be the https page that showed amazon.com/dp/<ASIN>".format(i))
        elif not isinstance(k.get("search"), str) or len(k["search"].split()) < 2:
            bad.append("pick {0}: needs an asin or a 'search' of brand + model (2+ words)".format(i))
        key = a or k.get("search", "").lower()
        if key in seen:
            bad.append("pick {0}: same product twice".format(i))
        seen.add(key)
        if k.get("checked") and not DATE.match(k["checked"]):
            bad.append("pick {0}: checked must be YYYY-MM-DD".format(i))
        texts += [k.get("name", ""), k.get("why", ""), k.get("bestFor", ""), k.get("notFor", "")]
        total += _words(" ".join([k.get("why", ""), k.get("bestFor", ""), k.get("notFor", "")]))

    body = p.get("body")
    h2 = 0
    if not isinstance(body, list) or not body:
        bad.append("body is empty")
        body = []
    for b in body:
        t = b.get("type")
        if t not in BLOCKS:
            bad.append("unknown block type {0!r}".format(t))
            continue
        if t in ("list", "steps") and not b.get("items"):
            bad.append(t + " has no items")
            continue
        if t == "table" and any(len(r) != len(b.get("head") or []) for r in b.get("rows") or [[]]):
            bad.append("table rows must match its head")
            continue
        if t not in ("list", "steps", "table") and not isinstance(b.get("text"), str):
            bad.append(t + " has no text")
            continue
        h2 += t == "h2"
        txt = _block_text(b)
        texts.append(txt)
        total += _words(txt)
        for m in MD_LINK.finditer(txt):
            if not SITE_LINK.match(m.group(2)):
                bad.append("link {0} not allowed in text (Amazon links go in picks only)".format(m.group(2)))
    if h2 < 2:
        bad.append("needs at least 2 h2 headings")
    faq = p.get("faq")
    if not isinstance(faq, list) or not 3 <= len(faq) <= 6 or any(not f.get("q") or not f.get("a") for f in faq):
        bad.append("needs 3-6 FAQ items with q and a")
    else:
        texts += [f["q"] + " " + f["a"] for f in faq]
    src = p.get("sources")
    if not isinstance(src, list) or not src or any(not s.get("label") or not str(s.get("url", "")).startswith("https://") for s in src):
        bad.append("needs sources, each with label and https url")
    joined = "\n".join(texts)
    if PRICE.search(joined):
        bad.append("no prices (Amazon rule): found " + repr(PRICE.search(joined).group(0)))
    if RATING.search(joined):
        bad.append("no star ratings (Amazon rule): found " + repr(RATING.search(joined).group(0)))
    if total < 600:
        bad.append("about {0} words; needs at least 600".format(total))
    return bad


def load():
    """(good posts newest first, problems)."""
    posts, problems, slugs = [], [], set()
    for path in sorted(glob.glob(os.path.join(POSTS_DIR, "*.json"))):
        fname = os.path.basename(path)
        try:
            with open(path, encoding="utf-8") as f:
                p = json.load(f)
        except ValueError as ex:
            problems.append("{0}: not valid JSON ({1})".format(fname, ex))
            continue
        bad = check_post(p, fname)
        if p.get("slug") in slugs:
            bad.append("slug already used")
        slugs.add(p.get("slug"))
        if bad:
            problems += ["{0}: {1}".format(fname, b) for b in bad]
        else:
            posts.append(p)
    posts.sort(key=lambda p: (p["published"], p["slug"]), reverse=True)
    return posts, problems


# ---------- rendering ----------

def inline(t):
    out, last = [], 0
    for m in MD_LINK.finditer(t):
        out.append(e(t[last:m.start()]))
        out.append('<a href="{0}">{1}</a>'.format(e(m.group(2)), e(m.group(1))))
        last = m.end()
    out.append(e(t[last:]))
    s = "".join(out)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)


def block_html(b):
    t = b["type"]
    if t in ("p", "h2", "h3"):
        return "<{0}>{1}</{0}>".format(t, inline(b["text"]))
    if t == "note":
        return '<p class="note">{0}</p>'.format(inline(b["text"]))
    if t in ("list", "steps"):
        tag = "ol" if t == "steps" else "ul"
        return "<{0}>{1}</{0}>".format(tag, "".join("<li>{0}</li>".format(inline(i)) for i in b["items"]))
    head = "".join("<th>{0}</th>".format(inline(h)) for h in b["head"])
    rows = "".join("<tr>{0}</tr>".format("".join("<td>{0}</td>".format(inline(c)) for c in r)) for r in b["rows"])
    cap = "<caption>{0}</caption>".format(inline(b["caption"])) if b.get("caption") else ""
    return '<div class="tw"><table>{0}<thead><tr>{1}</tr></thead><tbody>{2}</tbody></table></div>'.format(cap, head, rows)


def picks_html(picks):
    out = []
    for i, k in enumerate(picks, 1):
        out.append("""<li class="card" id="pick-{n}"><span class="num">{n}</span>
<div class="txt"><h3>{name}</h3><p>{why}</p>
<p><strong>Best for:</strong> {best}</p><p><strong>Skip it if:</strong> {nofor}</p></div>
<a class="btn" href="{link}" target="_blank" rel="sponsored nofollow noopener">{label}</a></li>""".format(
            n=i, name=e(k["name"]), why=inline(k["why"]), best=inline(k["bestFor"]), nofor=inline(k["notFor"]),
            link=e(amazon_link(k)), label="Check price on Amazon →" if k.get("asin") else "Find it on Amazon →"))
    return '<ol class="cards">' + "".join(out) + "</ol>"


def schema(p, url, org):
    items = [{"@type": "ListItem", "position": i, "name": k["name"], "url": url + "#pick-{0}".format(i)}
             for i, k in enumerate(p["picks"], 1)]
    graph = [
        {"@type": "Article", "@id": url + "#article", "headline": p["title"], "description": p["description"],
         "datePublished": p["published"], "dateModified": p["updated"], "inLanguage": "en",
         "mainEntityOfPage": url, "author": org, "publisher": org},
        {"@type": "ItemList", "name": p["title"], "itemListElement": items},
        {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": f["q"],
                                              "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in p["faq"]]},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Guides", "item": url.rsplit("/", 2)[0] + "/"},
            {"@type": "ListItem", "position": 2, "name": p["title"], "item": url}]},
    ]
    return '<script type="application/ld+json">{0}</script>'.format(
        json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False).replace("</", "<\\/"))


def post_page(p, page, site_url, disclosure):
    url = site_url("/guides/{0}/".format(p["slug"]))
    org = {"@type": "Organization", "name": "Pickixo", "url": "https://pickixo.com/"}
    upd = "" if p["updated"] == p["published"] else " · updated " + e(p["updated"])
    toc = "".join('<li><a href="#pick-{0}">{1}</a></li>'.format(i, e(k["name"])) for i, k in enumerate(p["picks"], 1))
    faq = "".join("<h3>{0}</h3><p>{1}</p>".format(inline(f["q"]), inline(f["a"])) for f in p["faq"])
    src = "".join('<li><a href="{0}" rel="nofollow noopener">{1}</a></li>'.format(e(s["url"]), e(s["label"])) for s in p["sources"])
    body = """<p class="kicker"><a href="/guides/">Buying guides</a> · {date}{upd}</p><h1>{title}</h1>
<p class="lead">{lead}</p>
<p class="note">{disc} We don't list prices: tap a pick to see today's price on Amazon.</p>
<article class="post"><h2>The short list</h2><ol>{toc}</ol>
{picks}
{body}
<h2>FAQ</h2>{faq}
<h2>Sources</h2><ul>{src}</ul></article>""".format(
        date=e(p["published"]), upd=upd, title=e(p["title"]), lead=inline(p["lead"]), disc=e(disclosure),
        toc=toc, picks=picks_html(p["picks"]), body="".join(block_html(b) for b in p["body"]), faq=faq, src=src)
    head = ('<meta property="og:title" content="{0}"><meta property="og:type" content="article">'
            '<meta property="og:description" content="{1}">{2}').format(e(p["title"]), e(p["description"]), schema(p, url, org))
    return page(p["title"] + " · Pickixo Picks", body, p["description"], url, head_extra=head)


def index_page(posts, page, site_url):
    items = "".join('<li><a href="/guides/{0}/">{1}</a><span>{2}</span><p class="muted">{3}</p></li>'.format(
        e(p["slug"]), e(p["title"]), e(p["published"]), e(p["description"])) for p in posts)
    body = """<section class="hero"><h1>Buying guides</h1>
<p class="lead">Short guides that answer one buying question each: what to get, who it suits, and who should skip it.</p></section>
<ul class="bloglist">{0}</ul>""".format(items or "<li>First guide coming soon.</li>")
    return page("Buying guides · Pickixo Picks", body,
                "Practical Amazon buying guides for home, kitchen, pets and more, with who should skip each pick.",
                site_url("/guides/"))


def render_all(out_dir, page, site_url, disclosure, write):
    """Writes /guides/ pages; returns [(path, lastmod)] for the sitemap."""
    posts, problems = load()
    for pr in problems:
        print("[guides] left out: " + pr)
    write(os.path.join(out_dir, "guides", "index.html"), index_page(posts, page, site_url))
    for p in posts:
        write(os.path.join(out_dir, "guides", p["slug"], "index.html"), post_page(p, page, site_url, disclosure))
    print("[guides] {0} guide(s) built".format(len(posts)))
    entries = [("/guides/", posts[0]["updated"] if posts else "")]
    return entries + [("/guides/{0}/".format(p["slug"]), p["updated"]) for p in posts]


if __name__ == "__main__":
    posts, problems = load()
    for pr in problems:
        print("✗ " + pr)
    print("{0} good guide(s), {1} problem(s)".format(len(posts), len(problems)))
    sys.exit(1 if problems else 0)
