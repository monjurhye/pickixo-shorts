/**
 * The rules every deals.pickixo.com post must pass. Used by build.mjs (a broken
 * post fails the deploy) and check.mjs (run before every commit). DEALS.md
 * explains them in words.
 */
import { readdirSync, readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';

export const ROOT = new URL('..', import.meta.url).pathname;
export const POSTS_DIR = join(ROOT, 'content', 'posts');
export const LINKS = JSON.parse(readFileSync(join(ROOT, 'links.json'), 'utf8')).brands;

const DATE = /^\d{4}-\d{2}-\d{2}$/;
const SLUG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const BLOCKS = new Set(['p', 'h2', 'h3', 'list', 'steps', 'note', 'table']);
const LINK = /\[([^\]]+)\]\(([^)\s]+)\)/g;
/** Plain links in text: this site, pickixo.com, or a pick's brand domain. */
const SITE_LINK = /^(\/[a-z0-9-]*\/?$|https:\/\/(deals\.)?pickixo\.com\/)/;

export function todayBd() {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Dhaka' }).format(new Date());
}

const host = (u) => { try { return new URL(u).hostname.replace(/^www\./, ''); } catch { return ''; } };
export const brandOwns = (brand, url) =>
  !!LINKS[brand] && LINKS[brand].domains.some((d) => host(url) === d || host(url).endsWith(`.${d}`));

/** The tracked link for a pick: the brand's Impact link, landing on `url`. */
export function trackedUrl(brand, url) {
  const b = LINKS[brand];
  return `${b.tracking}?subId1=deals&u=${encodeURIComponent(url)}`;
}

const words = (t) => t.replace(LINK, '$1').split(/\s+/).filter(Boolean).length;
const blockText = (b) =>
  b.type === 'list' || b.type === 'steps' ? b.items.join(' ')
    : b.type === 'table' ? [b.caption, ...b.head, ...b.rows.flat()].join(' ')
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
    const missing = ['slug', 'title', 'description', 'published', 'updated', 'lead'].filter((k) => typeof p[k] !== 'string' || !p[k].trim());
    if (missing.length) { bad(`missing ${missing.join(', ')}`); continue; }

    if (!SLUG.test(p.slug)) bad(`slug "${p.slug}": use lowercase a-z, 0-9 and hyphens`);
    if (seen.has(p.slug)) bad(`slug "${p.slug}" is already used`);
    seen.add(p.slug);
    if (file !== `${p.published}-${p.slug}.json`) bad(`file must be named ${p.published}-${p.slug}.json`);
    if (!DATE.test(p.published) || !DATE.test(p.updated)) bad('dates must be YYYY-MM-DD');
    if (p.updated < p.published) bad('updated is before published');
    if (p.title.length > 75) bad(`title is ${p.title.length} characters; keep it under 75`);
    if (p.description.length < 70 || p.description.length > 170) bad(`description is ${p.description.length} characters; keep it 70–170`);

    // picks: the products the post recommends, each with who should NOT buy it
    if (!Array.isArray(p.picks) || p.picks.length < 1 || p.picks.length > 8) bad('needs 1–8 picks');
    else p.picks.forEach((k, i) => {
      const at = `pick ${i + 1}`;
      for (const f of ['name', 'brand', 'url', 'why', 'bestFor', 'notFor']) if (!k[f] || typeof k[f] !== 'string') bad(`${at}: missing ${f}`);
      if (k.brand && !LINKS[k.brand]) bad(`${at}: brand "${k.brand}" is not in links.json`);
      else if (k.url && !brandOwns(k.brand, k.url)) bad(`${at}: url ${k.url} is not on ${LINKS[k.brand].domains.join(', ')}`);
      if (k.price && !/\(checked \d{4}-\d{2}-\d{2}\)/.test(k.price)) bad(`${at}: a price must end with "(checked YYYY-MM-DD)"`);
    });

    if (!Array.isArray(p.sources) || !p.sources.length) bad('needs at least 1 source (the official page the facts came from)');
    else for (const s of p.sources) if (!s.label || !/^https:\/\//.test(s.url || '')) bad('every source needs label and an https url');

    if (!Array.isArray(p.body) || !p.body.length) { bad('body is empty'); continue; }
    let total = words(p.lead);
    let h2 = 0;
    for (const b of p.body) {
      if (!BLOCKS.has(b.type)) { bad(`unknown block type "${b.type}"`); continue; }
      if ((b.type === 'list' || b.type === 'steps') && (!Array.isArray(b.items) || !b.items.length)) { bad(`${b.type} has no items`); continue; }
      if (b.type === 'table' && (!Array.isArray(b.head) || !Array.isArray(b.rows) || b.rows.some((r) => r.length !== b.head.length))) { bad('table rows must match its head'); continue; }
      if (!['list', 'steps', 'table'].includes(b.type) && typeof b.text !== 'string') { bad(`${b.type} has no text`); continue; }
      if (b.type === 'h2') h2 += 1;
      const text = blockText(b);
      total += words(text);
      for (const m of text.matchAll(LINK)) {
        const ok = SITE_LINK.test(m[2]) || Object.keys(LINKS).some((br) => brandOwns(br, m[2]));
        if (!ok) bad(`link "${m[2]}" is not allowed (this site, pickixo.com, or a brand domain in links.json)`);
      }
    }
    for (const k of p.picks || []) total += words(`${k.why} ${k.bestFor} ${k.notFor}`);
    if (h2 < 2) bad('needs at least 2 h2 headings');
    if (!Array.isArray(p.faq) || p.faq.length < 3 || p.faq.length > 6) bad('needs 3–6 FAQ items');
    else for (const f of p.faq) if (!f.q || !f.a) bad('every FAQ item needs q and a');
    if (total < 600) bad(`about ${total} words; a post needs at least 600`);
    posts.push(p);
  }
  posts.sort((a, b) => (a.published < b.published ? 1 : a.published > b.published ? -1 : a.slug < b.slug ? -1 : 1));
  return { posts, errors };
}
