# shop.pickixo.com/guides: Amazon buying guides, one a day

Written by Claude from a scheduled task (no API keys). Each guide answers one
buying question ("best X for Y"), so search engines and AI answers quote it and
the reader clicks through to Amazon with our tag `monjur09-20`
(`config/settings.json` → `store_tag`).

| What | Where |
|---|---|
| Guides | `data/shop_guides/posts/YYYY-MM-DD-<slug>.json` |
| Topic queue | `data/shop_guides/topics.json` |
| Code | `site/guides.py` (rules + pages), called by `site/build.py` |
| Check | `python3 site/guides.py` (must print 0 problems) |
| Build | `python3 site/build.py` → `public/guides/` |

The shop deploys on Cloudflare Pages (project `pickixo-shorts`) on every push to
`main`. A guide that breaks a rule is left out of the site, so always run the check.

## Daily routine

1. Take the first topic in `topics.json` whose `id` no guide uses yet (`"topic"`
   field). If none is left, append 10 new ones (US Amazon buyer questions, one
   niche each; niches as in `config/channels.json`).
2. Research with WebSearch/WebFetch: maker pages, spec sheets, retailer Q&A,
   independent reviews. Amazon.com itself cannot be fetched (robots), so never
   claim anything "on the Amazon page".
3. Choose 3–8 products that real brands sell on Amazon US. Each pick needs:
   - `search`: exact brand + model (the link becomes a tagged Amazon search), **or**
   - `asin` + `seen`: only when a page you fetched today showed
     `amazon.com/dp/<ASIN>` for exactly that product (`seen` = that page).
4. Write in English (shape below), list every page used in `sources`.
5. `python3 site/guides.py` and `python3 site/build.py` must pass. Commit only
   the new guide (and topics.json if changed) to `main`, push (rebase and retry
   on conflict; bots push to main all day).

## Hard rules (Amazon Associates + honesty)

- **No prices and no star ratings or review counts** anywhere. Amazon allows
  them only from its Product Advertising API. The check refuses `$12`,
  `4.5 out of 5`, `stars`, `★`.
- **No Amazon product images**, ever.
- **No invented experience:** no "we tested", "I've used it for months".
  Specs and facts come from the sources you fetched today.
- **Every pick has `notFor`**, specific enough that the wrong buyer recognises
  themselves. Returns cancel commissions; honest picks sell better.
- Links in body text only to this site or pickixo.com; Amazon links only
  through picks (the page adds `rel="sponsored nofollow"` and the disclosure).

## Shape of a guide

```json
{
  "slug": "pet-hair-removers-couch-car-seats",
  "topic": "<topic id>",
  "title": "Best … for … (2026)",            // under 75 characters
  "description": "70–170 characters",
  "published": "YYYY-MM-DD", "updated": "YYYY-MM-DD",
  "lead": "2–3 sentences that answer the question directly, naming the top picks.",
  "picks": [{"search": "Brand Model", "name": "…", "why": "…", "bestFor": "…",
             "notFor": "…", "checked": "YYYY-MM-DD"}],
  "body": [{"type": "h2", "text": "…"}, {"type": "p", "text": "… [link](/guides/…/)"},
           {"type": "table", "caption": "…", "head": ["…"], "rows": [["…"]]},
           {"type": "list" | "steps", "items": ["…"]}, {"type": "note", "text": "…"}],
  "faq": [{"q": "…", "a": "…"}],              // 3–6, real search questions
  "sources": [{"label": "…", "url": "https://…"}]
}
```

At least 600 words (lead + picks + body), at least 2 `h2`. The first sentence of
the lead should be quotable on its own: an AI answer will lift it.
