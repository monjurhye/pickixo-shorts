# deals.pickixo.com (Pickixo Deals): how a post is written

One post a day comparing software deals: AppSumo first, then the other Impact
brands in `links.json` (Bubble, ScalaHosting SPanel, Ultahost, Vodien, NordVPN,
InVideo, Trafft). Written by Claude from a scheduled task, no API keys. Each
post answers one real buying question so search engines and AI answers quote
it, and so the reader buys something they keep.

**The money rule:** half of past AppSumo sales were refunded (53.9% reversal
rate in Impact). A refund cancels the commission. Every pick must say who
should *skip* it, and we only recommend deals whose page and reviews hold up.

## Where things live

| What | Where |
|---|---|
| Posts | `sites/deals/content/posts/YYYY-MM-DD-<slug>.json` |
| Topic queue | `sites/deals/content/topics.json` |
| Brands and tracking links | `sites/deals/links.json` (from Impact → Brands → Active Contracts) |
| Current AppSumo deals with tracking links | `data/free_deals.json` (refreshed daily by the Medium workflow) |
| Rules check | `node sites/deals/check.mjs` |
| Build | `node sites/deals/build.mjs` → `sites/deals/dist/` |

Cloudflare Pages: root `sites/deals`, build `node build.mjs`, output `dist`,
production branch `main`, custom domain `deals.pickixo.com`.

## The daily routine

1. Take the first topic in `topics.json` whose `id` no post uses yet. If none
   is left, append 10 new ones first (same shape, only brands in links.json).
2. Research with WebFetch: the product's own pricing page, deal page and help
   articles. For AppSumo, the deal page (price, plans, limits, refund window,
   rating and review count, last updated) and its 1–3 star reviews, to write
   an honest "skip it if". For `appsumo-current` topics, choose 3–6 live deals
   from `data/free_deals.json`, and check each deal page loads and is on sale.
3. Write the post in English (shape below). Cite every page you used in
   `sources`.
4. `node sites/deals/check.mjs` and `node sites/deals/build.mjs` must pass.
5. Commit only the new post to `main` and push.

## Hard rules

- **Facts only from sources you fetched today**, listed in `sources`. Every
  price ends with `(checked YYYY-MM-DD)`. If a page will not load, leave the
  fact out.
- **No invented experience.** Never "I tested", "we used for 6 months", star
  ratings of our own, testimonials or user counts we did not read on the page.
  Quoting the page's own published rating ("4.3 from 940 reviews on AppSumo,
  December 2026") is fine.
- **Every pick has `notFor`**, concrete enough that the wrong buyer recognises
  themselves.
- **Fair to competitors.** Non-affiliate products (Calendly, Mailchimp, cPanel…)
  may be compared on facts and recommended when they are the better choice.
- **Links:** picks use `brand` + the official `url`; the build turns them into
  tracked links with `rel="sponsored"`. Body links only to this site,
  pickixo.com or brand domains in links.json.
- **One post a day.**

## Shape of a post (GEO)

```json
{
  "slug": "tidycal-vs-calendly",
  "topic": "tidycal-vs-calendly",
  "title": "Under 75 characters: the buyer's question or its answer",
  "description": "70–170 characters",
  "published": "YYYY-MM-DD",
  "updated": "YYYY-MM-DD",
  "lead": "One or two sentences that answer the question on their own, with the price.",
  "picks": [{
    "name": "TidyCal Individual Lifetime",
    "brand": "appsumo",
    "url": "https://appsumo.com/products/tidycal/",
    "price": "$29 once on AppSumo (checked YYYY-MM-DD)",
    "why": "What it does for this buyer, in one or two sentences.",
    "bestFor": "Who should buy it.",
    "notFor": "Who should skip it, and what to buy instead."
  }],
  "body": [
    { "type": "h2", "text": "The short answer" },
    { "type": "list", "items": ["..."] },
    { "type": "h2", "text": "What it costs over three years" },
    { "type": "table", "caption": "...", "head": ["Plan", "Price", "Three years"], "rows": [["...", "...", "..."]] },
    { "type": "note", "text": "Prices change; checked on … against the pages in Sources." },
    { "type": "steps", "items": ["How to decide…"] }
  ],
  "faq": [{ "q": "...", "a": "..." }],
  "sources": [{ "label": "Pricing page, checked YYYY-MM-DD", "url": "https://..." }]
}
```

- At least 600 words including picks; at least 2 `h2`; 3–6 FAQ; 1–8 picks.
- Lead with the answer and the price. Use a cost table whenever subscriptions
  are involved: three-year cost is what AI answers quote.
- The build adds the disclosure, author, Article + ItemList + FAQPage +
  Breadcrumb schema, brand pages, sitemap, RSS and llms.txt.
