/**
 * The rules every finds.pickixo.com post must pass. Used by build.mjs (a broken post
 * fails the deploy) and check.mjs (run before every commit). FINDS.md explains them.
 *
 * Products come only from feed/<topic>.json, written by the "Finds feed" GitHub
 * workflow from the AliExpress Affiliate API: a pick names a product id, and the build
 * takes its title, image, price and promotion link from the feed.
 */
import { readdirSync, readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';

export const ROOT = new URL('..', import.meta.url).pathname;
export const POSTS_DIR = join(ROOT, 'content', 'posts');
export const FEED_DIR = join(ROOT, 'feed');

const DATE = /^\d{4}-\d{2}-\d{2}$/;
const SLUG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const BLOCKS = new Set(['p', 'h2', 'h3', 'list', 'steps', 'note', 'table']);
const LINK = /\[([^\]]+)\]\(([^)\s]+)\)/g;
/** Links in text: this site or pickixo.com. Product links come only from the feed. */
const SITE_LINK = /^(\/[a-z0-9/-]*|https:\/\/([a-z]+\.)?pickixo\.com(\/\S*)?)$/;
/** Prices go stale: the build shows the feed price with its date, so text never states one. */
const PRICE = /(?:US\s?)?[$€£]\s?\d/;
const BRAND_WORDS = /\b(apple|airpods|iphone|samsung|xiaomi|nike|adidas|rolex|casio|gucci|sony|bose|dyson|lego|disney|marvel|pokemon|pok.mon|kirby|hello kitty|sanrio|anime|replica|1:1)\b/i;

export function todayBd() {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(new Date());
}

export function loadFeed(topic) {
  const f = join(FEED_DIR, `${topic}.json`);
  if (!existsSync(f)) return null;
  const feed = JSON.parse(readFileSync(f, 'utf8'));
  feed.byId = Object.fromEntries((feed.products || []).map((p) => [p.id, p]));
  return feed;
}

const words = (t) => t.replace(LINK, '$1').split(/\s+/).filter(Boolean).length;
const blockText = (b) =>
  b.type === 'list' || b.type === 'steps' ? b.items.join(' ')
    : b.type === 'table' ? [b.caption || '', ...b.head, ...b.rows.flat()].join(' ')
      : b.text;

export function loadPosts() {
  const errors = [];
  const posts = [];
  const seen = new Set();
  if (!existsSync(POSTS_DIR)) return { posts, errors };

  for (const file of readdirSync(POSTS_DIR).filter((f) => f.endsWith('.json')).sort()) {
    const bad = (why) => errors.push(`${file}: ${why}`);
    let p;
    try { p = JSON.parse(readFileSync(join(POSTS_DIR, file), 'utf8')); } catch (e) { bad(`not valid JSON (${e.message})`); continue; }
    const missing = ['slug', 'topic', 'title', 'description', 'published', 'updated', 'lead'].filter((k) => typeof p[k] !== 'string' || !p[k].trim());
    if (missing.length) { bad(`missing ${missing.join(', ')}`); continue; }

    if (!SLUG.test(p.slug)) bad(`slug "${p.slug}": use lowercase a-z, 0-9 and hyphens`);
    if (seen.has(p.slug)) bad(`slug "${p.slug}" is already used`);
    seen.add(p.slug);
    if (file !== `${p.published}-${p.slug}.json`) bad(`file must be named ${p.published}-${p.slug}.json`);
    if (!DATE.test(p.published) || !DATE.test(p.updated)) bad('dates must be YYYY-MM-DD');
    if (p.updated < p.published) bad('updated is before published');
    if (p.title.length > 75) bad(`title is ${p.title.length} characters; keep it under 75`);
    if (p.description.length < 70 || p.description.length > 170) bad(`description is ${p.description.length} characters; keep it 70–170`);

    const feed = loadFeed(p.topic);
    if (!feed) { bad(`no feed/${p.topic}.json (run the "Finds feed" workflow)`); continue; }
    p.feed = feed;

    let total = words(p.lead);
    const texts = [p.lead];
    if (!Array.isArray(p.picks) || p.picks.length < 4 || p.picks.length > 10) bad('needs 4–10 picks');
    else {
      const ids = new Set();
      p.picks.forEach((k, i) => {
        const at = `pick ${i + 1}`;
        for (const f of ['id', 'name', 'why', 'bestFor', 'notFor']) if (!k[f] || typeof k[f] !== 'string') bad(`${at}: missing ${f}`);
        if (k.id && !feed.byId[k.id]) bad(`${at}: product ${k.id} is not in feed/${p.topic}.json`);
        if (ids.has(k.id)) bad(`${at}: product ${k.id} used twice`);
        ids.add(k.id);
        if (k.name && BRAND_WORDS.test(k.name)) bad(`${at}: name "${k.name}" uses a brand name; describe the product instead`);
        texts.push(k.why, k.bestFor, k.notFor);
        total += words(`${k.why} ${k.bestFor} ${k.notFor}`);
      });
    }

    if (!Array.isArray(p.body) || !p.body.length) { bad('body is empty'); continue; }
    let h2 = 0;
    for (const b of p.body) {
      if (!BLOCKS.has(b.type)) { bad(`unknown block type "${b.type}"`); continue; }
      if ((b.type === 'list' || b.type === 'steps') && (!Array.isArray(b.items) || !b.items.length)) { bad(`${b.type} has no items`); continue; }
      if (b.type === 'table' && (!Array.isArray(b.head) || !Array.isArray(b.rows) || b.rows.some((r) => r.length !== b.head.length))) { bad('table rows must match its head'); continue; }
      if (!['list', 'steps', 'table'].includes(b.type) && typeof b.text !== 'string') { bad(`${b.type} has no text`); continue; }
      if (b.type === 'h2') h2 += 1;
      const text = blockText(b);
      texts.push(text);
      total += words(text);
      for (const m of text.matchAll(LINK)) if (!SITE_LINK.test(m[2])) bad(`link "${m[2]}" is not allowed (this site or pickixo.com only)`);
    }
    if (h2 < 2) bad('needs at least 2 h2 headings');
    if (!Array.isArray(p.faq) || p.faq.length < 3 || p.faq.length > 6) bad('needs 3–6 FAQ items');
    else for (const f of p.faq) { if (!f.q || !f.a) bad('every FAQ item needs q and a'); else texts.push(f.a); }
    const priced = texts.find((t) => PRICE.test(t || ''));
    if (priced) bad(`no prices in the text (the build shows the feed price with its date): "${priced.match(PRICE)[0]}…"`);
    if (total < 600) bad(`about ${total} words; a post needs at least 600`);
    posts.push(p);
  }
  posts.sort((a, b) => (a.published < b.published ? 1 : a.published > b.published ? -1 : a.slug < b.slug ? -1 : 1));
  return { posts, errors };
}
