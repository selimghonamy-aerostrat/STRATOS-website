// Tell Bing, Yandex, Seznam, Naver and Yep (via IndexNow) that pages changed.
// Usage, after a production deploy:
//   node scripts/indexnow.mjs              -> every URL in sitemap.xml
//   node scripts/indexnow.mjs /about /tms  -> just these paths
// The key file must stay deployed at https://aero-strat.com/<KEY>.txt
import { readFileSync } from 'node:fs';

const HOST = 'aero-strat.com';
const KEY = '0790cee3ef27844194c3e76ea620a11b';
const root = new URL('..', import.meta.url);

const args = process.argv.slice(2);
const urlList = args.length
  ? args.map((p) => `https://${HOST}${p.startsWith('/') ? p : '/' + p}`)
  : [...readFileSync(new URL('sitemap.xml', root), 'utf8').matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1]);

const res = await fetch('https://api.indexnow.org/indexnow', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json; charset=utf-8' },
  body: JSON.stringify({ host: HOST, key: KEY, keyLocation: `https://${HOST}/${KEY}.txt`, urlList }),
});
console.log(`IndexNow: HTTP ${res.status} for ${urlList.length} URL(s)`);
if (res.status >= 300) { console.log(await res.text()); process.exit(1); }
