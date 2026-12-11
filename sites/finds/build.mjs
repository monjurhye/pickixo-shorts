/**
 * Builds finds.pickixo.com (Pickixo Finds) into dist/: plain HTML, no framework, no API.
 *
 *   node sites/finds/build.mjs
 *
 * Cloudflare Pages: root directory sites/finds, build command `node build.mjs`,
 * output directory `dist`, custom domain finds.pickixo.com.
 */
import { mkdirSync, rmSync, writeFileSync, copyFileSync } from 'node:fs';
import { join } from 'node:path';
import { ROOT, loadPosts, todayBd } from './lib/rules.mjs';

const SITE = 'https://finds.pickixo.com';
const MAIN = 'https://pickixo.com';
const OUT = join(ROOT, 'dist');
const ORG_ID = `${MAIN}/#organization`;
const FOUNDER_ID = `${MAIN}/#founder`;
const BRAND = 'Pickixo Finds';

const { posts: all, errors } = loadPosts();
if (errors.length) {
  console.error('[finds] build stopped, fix these first:');
  for (const e of errors) console.error(`  - ${e}`);
  process.exit(1);
}
const today = todayBd();
const posts = all.filter((p) => p.published <= today);

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const ld = (o) => JSON.stringify({ '@context': 'https://schema.org', '@graph': o }).replace(/</g, '\\u003c');

/** [words](url): only this site or pickixo.com (rules.mjs checks). */
function inline(text) {
  let out = '';
  let last = 0;
  for (const m of text.matchAll(/\[([^\]]+)\]\(([^)\s]+)\)/g)) {
    out += esc(text.slice(last, m.index));
    const url = m[2];
    out += `<a href="${esc(url.startsWith('/') ? SITE + url : url)}">${esc(m[1])}</a>`;
    last = m.index + m[0].length;
  }
  return out + esc(text.slice(last));
}

const date = (iso, short = false) => new Intl.DateTimeFormat('en-GB', {
  day: 'numeric', month: short ? 'short' : 'long', year: 'numeric', timeZone: 'UTC',
}).format(new Date(iso));

const CSS = `
:root{--bg:#f8f5ef;--surface:#fffdf9;--ink:#1d1a16;--muted:#5b544b;--subtle:#857c70;--border:#e6dfd3;--accent:#a3472c}
@media (prefers-color-scheme:dark){:root{--bg:#16130f;--surface:#1e1a15;--ink:#f1ece4;--muted:#c4bbae;--subtle:#968c7f;--border:#332d25;--accent:#e08a6a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.65 Inter,"Noto Sans Bengali",system-ui,sans-serif}
:lang(bn){font-family:"Noto Sans Bengali",Inter,system-ui,sans-serif}
a{color:var(--accent);text-underline-offset:2px}
.wrap{max-width:46rem;margin:0 auto;padding:0 1.1rem}
header.site{border-bottom:1px solid var(--border)}header.site .wrap{display:flex;align-items:center;justify-content:space-between;height:3.6rem}
.brand{font-weight:700;color:var(--ink);text-decoration:none}.brand span{color:var(--accent)}
nav.top a{color:var(--muted);text-decoration:none;margin-left:1rem;font-size:.92rem}
.eyebrow{font-size:.75rem;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:var(--subtle);margin:2rem 0 0}
.eyebrow a{color:inherit;text-decoration:none}
h1{font-size:2.05rem;line-height:1.2;margin:.6rem 0 0}h2{font-size:1.4rem;margin:2.4rem 0 0}h3{font-size:1.1rem;margin:1.6rem 0 0}
.lead{font-size:1.18rem;color:var(--muted);margin:1rem 0 0}.meta{font-size:.88rem;color:var(--subtle);margin:1rem 0 0}
.head{border-bottom:1px solid var(--border);padding-bottom:1.8rem}
article p,article li{color:var(--muted)}article li{margin:.35rem 0}
.note{border:1px solid var(--border);background:var(--surface);border-radius:12px;padding:.8rem 1rem;font-size:.95rem}
.card{margin:3rem 0 0;border:1px solid var(--border);background:var(--surface);border-radius:14px;padding:1.2rem}
.card .name{font-size:1.15rem;font-weight:600;margin:.4rem 0 0}.card p{margin:.3rem 0 0;color:var(--muted);font-size:.95rem}
.btns{display:flex;flex-wrap:wrap;gap:.6rem;margin-top:1rem}.btn{display:inline-block;border-radius:999px;padding:.5rem 1rem;font-weight:600;font-size:.9rem;text-decoration:none;background:var(--ink);color:var(--bg)}
.pick img{float:right;margin:0 0 .6rem 1rem;border-radius:10px;width:140px;height:140px;object-fit:cover}.price{font-weight:600;color:var(--ink)!important}.price s{color:var(--subtle);font-weight:400}.btn.alt{background:transparent;color:var(--ink);border:1px solid var(--border)}
ul.posts{list-style:none;padding:0;margin:1.5rem 0 0}ul.posts li{border-bottom:1px solid var(--border);padding:1.2rem 0}
ul.posts h2{font-size:1.15rem;margin:.25rem 0 0}ul.posts h2 a{color:var(--ink);text-decoration:none}ul.posts p{margin:.3rem 0 0;color:var(--muted)}
.small{font-size:.85rem;color:var(--subtle)}.chips a{display:inline-block;margin:.25rem .4rem 0 0;padding:.2rem .7rem;border:1px solid var(--border);border-radius:999px;font-size:.85rem;color:var(--muted);text-decoration:none}
footer.site{border-top:1px solid var(--border);margin-top:4rem;padding:1.6rem 0 3rem;font-size:.88rem;color:var(--subtle)}footer.site a{color:var(--muted)}
`;


function page({ title, description, path, body, schema, index = true, type = 'website', extraMeta = '' }) {
  const url = `${SITE}${path}`;
  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>${esc(title)}</title>
<meta name="description" content="${esc(description)}">
<link rel="canonical" href="${url}">
<meta name="robots" content="${index ? 'index, follow, max-image-preview:large, max-snippet:-1' : 'noindex, follow'}">
<meta property="og:type" content="${type}">
<meta property="og:site_name" content="${BRAND}">
<meta property="og:title" content="${esc(title)}">
<meta property="og:description" content="${esc(description)}">
<meta property="og:url" content="${url}">
<meta property="og:image" content="${MAIN}/og.png">
<meta property="og:locale" content="en_US">
<meta name="twitter:card" content="summary_large_image">
${extraMeta}
<link rel="alternate" type="application/rss+xml" title="${BRAND}" href="${SITE}/feed.xml">
<link rel="icon" href="${MAIN}/icon.svg">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap">
<style>${CSS}</style>
${schema ? `<script type="application/ld+json">${ld(schema)}</script>` : ''}
</head>
<body>
<header class="site"><div class="wrap"><a class="brand" href="${SITE}/">Pickixo <span>Finds</span></a>
<nav class="top"><a href="${SITE}/how-we-pick/">How we pick</a><a href="${MAIN}/">pickixo.com</a></nav></div></header>
<main id="main" class="wrap">
${body}
</main>
<footer class="site"><div class="wrap">
<p>Written by <a href="${MAIN}/experience">Md. Monjurul Hye</a> for <a href="${MAIN}/">Pickixo</a> (Mohanganj, Netrokona, Bangladesh).</p>
<p>Product links are AliExpress affiliate links: if you buy through them we may earn a commission, at no extra cost to you. It never decides what we recommend or say. <a href="${SITE}/how-we-pick/">How we pick</a>.</p>
<p><a href="${SITE}/">All posts</a> · <a href="${SITE}/feed.xml">RSS</a> · <a href="${MAIN}/privacy">Privacy</a> · <a href="${MAIN}/contact">Contact</a></p>
</div></footer>
</body>
</html>
`;
}

const breadcrumb = (items) => ({
  '@type': 'BreadcrumbList',
  itemListElement: items.map((it, i) => ({ '@type': 'ListItem', position: i + 1, name: it.name, item: it.url })),
});
const postUrl = (p) => `${SITE}/${p.slug}/`;
const listItem = (p) => `<li>
<p class="small"><time datetime="${p.published}">${date(p.published, true)}</time> · ${p.picks.length} picks</p>
<h2><a href="${postUrl(p)}">${esc(p.title)}</a></h2>
<p>${esc(p.description)}</p></li>`;

function renderBlock(b) {
  switch (b.type) {
    case 'h2': return `<h2>${esc(b.text)}</h2>`;
    case 'h3': return `<h3>${esc(b.text)}</h3>`;
    case 'list': return `<ul>${b.items.map((t) => `<li>${inline(t)}</li>`).join('')}</ul>`;
    case 'steps': return `<ol>${b.items.map((t) => `<li>${inline(t)}</li>`).join('')}</ol>`;
    case 'note': return `<p class="note">${inline(b.text)}</p>`;
    case 'table': return `<table>${b.caption ? `<caption>${esc(b.caption)}</caption>` : ''}<thead><tr>${b.head.map((h) => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${b.rows.map((r) => `<tr>${r.map((c) => `<td>${inline(c)}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
    default: return `<p>${inline(b.text)}</p>`;
  }
}

const money = (v, cur) => (v ? `${cur === 'USD' ? 'US $' : `${cur} `}${v}` : '');
const pickCard = (k, i, feed) => {
  const f = feed.byId[k.id];
  const was = f.original_price && f.original_price !== f.price ? ` <s>${esc(money(f.original_price, f.currency))}</s>` : '';
  return `<div class="pick card" id="pick-${i + 1}">
<img src="${esc(f.image)}" alt="${esc(k.name)}" width="175" height="175" loading="lazy" referrerpolicy="no-referrer">
<p class="name">${i + 1}. ${esc(k.name)}</p>
<p class="price">${esc(money(f.price, f.currency))}${was} <span class="small">on ${date(feed.fetched, true)}, may have changed · ${esc(f.positive_feedback)} positive feedback</span></p>
<p>${inline(k.why)}</p>
<p><strong>Best for:</strong> ${esc(k.bestFor)}</p><p><strong>Skip it if:</strong> ${esc(k.notFor)}</p>
<div class="btns"><a class="btn" href="${esc(f.link)}" rel="sponsored nofollow noopener" target="_blank">See it on AliExpress</a></div>
</div>`;
};

function write(rel, text) {
  const file = join(OUT, rel);
  mkdirSync(join(file, '..'), { recursive: true });
  writeFileSync(file, text);
}

rmSync(OUT, { recursive: true, force: true });
mkdirSync(OUT, { recursive: true });

for (const p of posts) {
  const url = postUrl(p);
  const schema = [
    {
      '@type': 'Article', '@id': `${url}#post`, mainEntityOfPage: url, url,
      headline: p.title, description: p.description, datePublished: p.published, dateModified: p.updated,
      inLanguage: 'en', image: `${MAIN}/og.png`,
      author: { '@type': 'Person', '@id': FOUNDER_ID, name: 'Md. Monjurul Hye', url: `${MAIN}/experience` },
      publisher: { '@type': 'Organization', '@id': ORG_ID, name: 'Pickixo', url: `${MAIN}/` },
      citation: (p.sources || []).map((s) => s.url),
    },
    {
      '@type': 'ItemList', '@id': `${url}#picks`, name: `Picks: ${p.title}`,
      itemListElement: p.picks.map((k, i) => ({ '@type': 'ListItem', position: i + 1, name: k.name, url: `${url}#pick-${i + 1}` })),
    },
    breadcrumb([{ name: BRAND, url: `${SITE}/` }, { name: p.title, url }]),
    {
      '@type': 'FAQPage', '@id': `${url}#faq`,
      mainEntity: p.faq.map((f) => ({ '@type': 'Question', name: f.q, acceptedAnswer: { '@type': 'Answer', text: f.a } })),
    },
  ];
  const body = `<article>
<div class="head">
<p class="eyebrow"><a href="${SITE}/">AliExpress buying guides</a></p>
<h1>${esc(p.title)}</h1>
<p class="lead">${esc(p.lead)}</p>
<p class="meta">By <a href="${MAIN}/experience">Md. Monjurul Hye</a> · Published <time datetime="${p.published}">${date(p.published)}</time>${
    p.updated !== p.published ? ` · Updated <time datetime="${p.updated}">${date(p.updated)}</time>` : ''}</p>
<p class="disclose">Affiliate disclosure: the "See it on AliExpress" buttons are affiliate links. If you buy through them we may earn a commission at no extra cost to you. Prices and sales numbers come from AliExpress on the date shown and change often.</p>
</div>
<h2>${p.picks.length > 1 ? 'Our picks' : 'Our pick'}</h2>
<div class="picks">${p.picks.map((k, i) => pickCard(k, i, p.feed)).join('\n')}</div>
${p.body.map(renderBlock).join('\n')}
<h2>Questions</h2>
${p.faq.map((f) => `<h3>${esc(f.q)}</h3><p>${esc(f.a)}</p>`).join('\n')}
${p.sources && p.sources.length ? `<h2>Sources</h2>
<ul class="sources">${p.sources.map((s) => `<li><a href="${esc(s.url)}" rel="nofollow">${esc(s.label)}</a></li>`).join('')}</ul>` : ''}
</article>`;
  write(`${p.slug}/index.html`, page({
    title: `${p.title} · ${BRAND}`, description: p.description, path: `/${p.slug}/`, body, schema, type: 'article',
    extraMeta: `<meta property="article:published_time" content="${p.published}"><meta property="article:modified_time" content="${p.updated}">`,
  }));
}

write('how-we-pick/index.html', page({
  title: `How we pick · ${BRAND}`,
  description: 'How Pickixo Finds chooses AliExpress products, where prices and numbers come from, and how affiliate links work on this site.',
  path: '/how-we-pick/',
  body: `<div class="head"><h1>How we pick</h1><p class="lead">We write for people deciding whether a cheap AliExpress product is worth the wait and the risk, and we would rather you skip one than buy something you send back.</p></div>
<h2>Where the products come from</h2><p>Each guide starts from AliExpress best sellers for its topic, fetched through the AliExpress affiliate program. We leave out branded and look-alike products, and anything under 90% positive seller feedback. Prices, discounts and feedback shown on a guide are from the date printed next to them.</p>
<h2>What we do not do</h2><ul><li>We do not say we tested or used a product unless we did.</li><li>We do not invent reviews or ratings.</li><li>We do not rank by commission.</li></ul>
<h2>Before you buy on AliExpress</h2><ul><li>Check the current price, the shipping time to your country and the seller's return policy on the product page.</li><li>Read the newest reviews with photos.</li><li>Check sizes and plug types for your country.</li></ul>
<h2>Affiliate links</h2><p>"See it on AliExpress" buttons are affiliate links. If you buy through one, we may earn a commission at no extra cost to you. Every pick also says who should skip it.</p>
<h2>Who writes this</h2><p><a href="${MAIN}/experience">Md. Monjurul Hye</a>, founder of <a href="${MAIN}/">Pickixo</a>, a small software studio in Bangladesh.</p>`,
}));

write('index.html', page({
  title: `${BRAND}: AliExpress buying guides`,
  description: 'Short buying guides to AliExpress best sellers: what is worth ordering, who each pick suits, and who should skip it.',
  path: '/', index: posts.length > 0,
  schema: [{ '@type': 'Blog', '@id': `${SITE}/#blog`, name: BRAND, url: `${SITE}/`, inLanguage: 'en',
    publisher: { '@type': 'Organization', '@id': ORG_ID, name: 'Pickixo', url: `${MAIN}/` },
    blogPost: posts.slice(0, 20).map((p) => ({ '@id': `${postUrl(p)}#post` })) }],
  body: `<div class="head"><p class="eyebrow">Pickixo Finds</p><h1>AliExpress finds, checked before you order</h1>
<p class="lead">Short guides to AliExpress best sellers: what is worth the wait, who each pick suits, and who should skip it.</p></div>
${posts.length ? `<ul class="posts">${posts.map(listItem).join('')}</ul>` : '<p>The first post is on its way.</p>'}`,
}));

write('404.html', page({ title: `Not found · ${BRAND}`, description: 'This page does not exist.', path: '/404', index: false,
  body: `<div class="head"><h1>Page not found</h1><p class="lead"><a href="${SITE}/">See all posts</a></p></div>` }));

const urls = [
  ...(posts.length ? [{ loc: `${SITE}/`, lastmod: posts[0].updated }, { loc: `${SITE}/how-we-pick/`, lastmod: posts[posts.length - 1].published }] : []),
  ...posts.map((p) => ({ loc: postUrl(p), lastmod: p.updated })),
];
write('sitemap.xml', `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls.map((u) => `<url><loc>${u.loc}</loc><lastmod>${u.lastmod}</lastmod></url>`).join('\n')}\n</urlset>\n`);
write('robots.txt', `User-agent: *\nAllow: /\n\nSitemap: ${SITE}/sitemap.xml\n`);
write('feed.xml', `<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>\n<title>${BRAND}</title><link>${SITE}/</link><description>AliExpress buying guides</description>\n${posts.slice(0, 30).map((p) => `<item><title>${esc(p.title)}</title><link>${postUrl(p)}</link><guid>${postUrl(p)}</guid><pubDate>${new Date(`${p.published}T03:00:00Z`).toUTCString()}</pubDate><description>${esc(p.description)}</description></item>`).join('\n')}\n</channel></rss>\n`);
write('llms.txt', [
  `# ${BRAND}`, '',
  '> Buying guides to AliExpress best sellers, each pick with who it suits and who should skip it.', '',
  `Written by Md. Monjurul Hye, founder of Pickixo (${MAIN}). Products, prices and seller feedback come from the AliExpress affiliate program on the date shown on each guide. Affiliate links are disclosed on every post.`, '',
  '## Posts', '',
  ...posts.slice(0, 100).map((p) => `- [${p.title}](${postUrl(p)}): ${p.description}`), '',
].join('\n'));
copyFileSync(join(ROOT, 'static', '_headers'), join(OUT, '_headers'));

console.log(`[finds] ${posts.length} post(s) live, ${all.length - posts.length} scheduled; ${urls.length} sitemap URLs → dist/`);
