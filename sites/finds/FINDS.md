# finds.pickixo.com (Pickixo Finds): AliExpress buying guides, one a day

English, for buyers anywhere. Written by Claude from a scheduled task (no API
keys). Each guide answers one buying question ("best budget mechanical
keyboards on AliExpress") so search engines and AI answers quote it, and the
reader clicks through an AliExpress affiliate link (tracking ID `Blog`).

## Where things live

| What | Where |
|---|---|
| Guides | `sites/finds/content/posts/YYYY-MM-DD-<slug>.json` |
| Topic queue | `sites/finds/content/topics.json` |
| Products per topic | `sites/finds/feed/<topic-id>.json` (do not edit by hand) |
| Feed script | `pipeline/finds_feed.py`, run by `.github/workflows/finds.yml` daily (00:20–00:40 UTC); keeps 5 topics ready |
| Check | `node sites/finds/check.mjs` |
| Build | `node sites/finds/build.mjs` → `sites/finds/dist/` |

Cloudflare Pages project `pickixo-finds`: root `sites/finds`, build
`node build.mjs`, output `dist`, branch `main`, watch path `sites/finds/*`,
custom domain `finds.pickixo.com`.

## The daily routine

1. `git pull`. Take the first topic in `topics.json` whose `id` no guide uses yet
   **and** that has a `feed/<id>.json` with at least 8 products. If none has a
   feed, stop and report (the feed workflow has not run); do not invent products.
2. Read the feed. Choose 5–8 products that fit the question and are genuinely
   different from each other (not five colours of one item). Prefer high
   `sold_recently` and `positive_feedback`; skip anything that looks branded,
   a look-alike, unsafe (cheap chargers without any certification claim on a
   high-wattage listing, baby items that touch food with no material stated),
   or off-topic.
3. Optionally WebFetch the AliExpress product page (`https://www.aliexpress.com/item/<id>.html`)
   for specs; if it does not load, write only from the feed title and general
   knowledge of the product type, and say what the buyer should check.
4. Write the guide (shape below) in plain English.
5. `node sites/finds/check.mjs` and `node sites/finds/build.mjs` must pass. Commit
   only the new guide (and topics.json if changed) to `main`, push; rebase and
   retry on conflict (bots push to main all day).
6. When fewer than 8 unused topics are left, append 10 new ones (2–3 AliExpress
   search keywords each, no brand names).

## Hard rules

- **Products only from the feed**: a pick is `{"id": "<product id from the feed>", …}`.
  The build takes title, image, price and the affiliate link from the feed.
  Never type a product link.
- **No prices in the text.** The build shows the feed price with its date.
- **No famous-brand names in pick names** (no "AirPods-style", no licensed characters). The maker's own brand (AULA, MCHOSE, Kailh) is fine; otherwise describe the product:
  "75% hot-swap wireless mechanical keyboard".
- **No invented experience**: never "we tested", "I've used it". You may say
  what the listing says and what buyers of this kind of product usually check.
- **Every pick has `notFor`.** AliExpress returns are slow; an honest "skip it if"
  prevents refunds, which cancel commissions.
- Always include practical buying advice: shipping time, plug/size variants,
  "choose the right option in the listing", reading photo reviews.

## Shape of a guide

```json
{
  "slug": "budget-mechanical-keyboards-aliexpress",
  "topic": "budget-mechanical-keyboards",
  "title": "Best budget mechanical keyboards on AliExpress (2026)",
  "description": "70–170 characters",
  "published": "YYYY-MM-DD", "updated": "YYYY-MM-DD",
  "lead": "2–3 sentences answering the question directly.",
  "picks": [{"id": "1005006…", "name": "Short descriptive name", "why": "…",
             "bestFor": "…", "notFor": "…"}],
  "body": [{"type": "h2", "text": "…"}, {"type": "p", "text": "…"},
           {"type": "table", "caption": "…", "head": ["…"], "rows": [["…"]]},
           {"type": "list" | "steps", "items": ["…"]}, {"type": "note", "text": "…"}],
  "faq": [{"q": "…", "a": "…"}],
  "sources": [{"label": "…", "url": "https://…"}]
}
```

4–10 picks, at least 600 words, at least 2 `h2`, 3–6 FAQ. `sources` is optional
(the feed is the main source); list any page you fetched.
