// node sites/deals/check.mjs  — run before every commit to deals.pickixo.com.
import { loadPosts, todayBd } from './lib/rules.mjs';

const { posts, errors } = loadPosts();
if (errors.length) {
  console.error(`✗ ${errors.length} problem(s):`);
  for (const e of errors) console.error(`  - ${e}`);
  process.exit(1);
}
const today = todayBd();
console.log(`✓ ${posts.length} post(s) pass; ${posts.filter((p) => p.published <= today).length} live as of ${today} (Asia/Dhaka)`);
