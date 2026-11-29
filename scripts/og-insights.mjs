// Share images (1200x630) for the Insights section.
// Reads md/insights/*.md front matter (title, eyebrow) and writes
// uploads/insights/<slug>.png, plus uploads/insights/index.png for /insights.
// Run: cd scripts && node og-insights.mjs   (then python3 build-insights.py)
// Brand: navy #001538, white lockup, coral swoosh #FF5A13, Open Sauce One.
// No product screens here, so no "Sample data" label is needed.
import { readFileSync, readdirSync, mkdirSync } from 'node:fs';
import puppeteer from 'puppeteer-core';

const ROOT = new URL('..', import.meta.url);
const CHROME = process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const font = (w) => readFileSync(new URL(`fonts/open-sauce-one-latin-${w}-normal.woff2`, ROOT)).toString('base64');
const logo = readFileSync(new URL('uploads/svg/aerostrat-lockup-tagline-white.svg', ROOT), 'utf8');
const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');

const cards = readdirSync(new URL('md/insights/', ROOT))
  .filter((f) => f.endsWith('.md') && f !== 'index.md')
  .map((f) => {
    const fm = readFileSync(new URL(`md/insights/${f}`, ROOT), 'utf8').match(/^---\n([\s\S]*?)\n---/)[1];
    const get = (k) => (fm.match(new RegExp(`^${k}: (.*)$`, 'm')) || [])[1];
    return { slug: f.replace(/\.md$/, ''), title: get('title'), eyebrow: get('eyebrow') };
  });
cards.push({ slug: 'index', title: 'Insights on EBT, CBTA and airline training', eyebrow: 'Insights' });

const html = (c) => `<!doctype html><html><head><style>
@font-face{font-family:OS;font-weight:600;src:url(data:font/woff2;base64,${font(600)}) format('woff2')}
@font-face{font-family:OS;font-weight:700;src:url(data:font/woff2;base64,${font(700)}) format('woff2')}
*{margin:0;box-sizing:border-box}
body{width:1200px;height:630px;background:#001538;color:#fff;font-family:OS,sans-serif;position:relative;overflow:hidden}
.glow{position:absolute;right:-220px;top:-260px;width:760px;height:760px;border-radius:50%;background:radial-gradient(circle,rgba(0,52,140,.85),rgba(0,21,56,0) 70%)}
.logo{position:absolute;left:72px;top:64px;height:58px}.logo svg{height:58px;width:auto}
.eyebrow{position:absolute;left:72px;top:212px;font-weight:600;font-size:22px;letter-spacing:.22em;text-transform:uppercase;color:#3F9EE8}
h1{position:absolute;left:72px;top:254px;width:1000px;font-weight:700;font-size:${c.title.length > 48 ? 58 : 66}px;line-height:1.08;letter-spacing:-.02em}
.swoosh{position:absolute;left:72px;bottom:96px;width:140px;height:5px;border-radius:3px;background:#FF5A13}
.url{position:absolute;left:72px;bottom:52px;font-weight:600;font-size:22px;color:#B4B4B4}
</style></head><body><div class="glow"></div><div class="logo">${logo}</div>
<div class="eyebrow">${esc(c.eyebrow)}</div><h1>${esc(c.title)}</h1>
<div class="swoosh"></div><div class="url">aero-strat.com/insights</div></body></html>`;

mkdirSync(new URL('uploads/insights/', ROOT), { recursive: true });
const browser = await puppeteer.launch({ executablePath: CHROME, headless: true });
const page = await browser.newPage();
await page.setViewport({ width: 1200, height: 630, deviceScaleFactor: 1 });
for (const c of cards) {
  await page.setContent(html(c), { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: new URL(`uploads/insights/${c.slug}.png`, ROOT).pathname, type: 'png' });
  console.log('✓', c.slug);
}
await browser.close();
