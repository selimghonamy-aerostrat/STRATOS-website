#!/usr/bin/env python3
"""Build the Insights section from md/insights/*.md.

Source of truth: md/insights/<slug>.md (front matter + Markdown). The same
file is served to AI assistants at /insights/<slug>.md.

Writes / updates:
  insights/index.html, insights/<slug>.html   static pages (no JS runtime)
  vercel.json        rewrites + headers for /insights...
  sitemap.xml        block between <!-- INSIGHTS:START --> / <!-- INSIGHTS:END -->
  llms.txt           "## Insights" section between INSIGHTS markers
  llms-full.txt      article text between INSIGHTS markers

Run from anywhere:  python3 scripts/build-insights.py
Then commit, push main1, and run: node scripts/indexnow.mjs /insights ...
"""
import html, json, re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'md' / 'insights'
OUT = ROOT / 'insights'
SITE = 'https://aero-strat.com'
OG = SITE + '/uploads/brand/og-image.png?v=tm2'
OG_DIR = ROOT / 'uploads' / 'insights'   # made by scripts/og-insights.mjs

def og_for(slug):
    return f'{SITE}/uploads/insights/{slug}.png' if (OG_DIR / f'{slug}.png').exists() else OG
ORDER = ['mixed-vs-baseline-ebt', 'ebt-grading-scale-explained',
         'ebt-vs-cbta', 'icao-nine-pilot-competencies',
         'easa-ebt-implementation-steps', 'what-is-a-training-management-system']
INDEX_TITLE = 'Insights: EBT, CBTA and airline training'
INDEX_DESC = ('Practical guides on evidence-based training, competency-based training and '
              'assessment, the ICAO pilot competencies and airline training management.')

# ---------------------------------------------------------------- markdown
def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)
    t = t.replace('[CONFIRM]', '<mark class="confirm">[CONFIRM]</mark>')
    def link(m):
        text, url = m.group(1), m.group(2)
        href = url[len(SITE):] or '/' if url.startswith(SITE) else url
        ext = '' if href.startswith('/') else ' rel="noopener"'
        return f'<a href="{html.escape(href)}"{ext}>{text}</a>'
    t = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', link, t)
    t = re.sub(r'(?<!["=>])(https?://[^\s<]+[^\s<.,;)])',
               lambda m: f'<a href="{m.group(1)}" rel="noopener">{m.group(1)}</a>', t)
    return t

def slugify(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')

def md_to_html(md):
    lines, out, i, toc = md.split('\n'), [], 0, []
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1; continue
        if ln.startswith('### '):
            out.append(f'<h3>{inline(ln[4:])}</h3>'); i += 1; continue
        if ln.startswith('## '):
            t = ln[3:]; sid = slugify(t); toc.append((sid, t))
            out.append(f'<h2 id="{sid}">{inline(t)}</h2>'); i += 1; continue
        if ln.startswith('> '):
            out.append(f'<p class="lede">{inline(ln[2:])}</p>'); i += 1; continue
        if ln.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].startswith('|'):
                rows.append([c.strip() for c in lines[i].strip().strip('|').split('|')]); i += 1
            head, body = rows[0], [r for r in rows[2:]]
            th = ''.join(f'<th scope="col">{inline(c)}</th>' for c in head)
            tb = ''.join('<tr>' + ''.join(
                (f'<th scope="row">{inline(c)}</th>' if k == 0 else f'<td>{inline(c)}</td>')
                for k, c in enumerate(r)) + '</tr>' for r in body)
            out.append(f'<div class="wrap" tabindex="0" role="region" aria-label="Table">'
                       f'<table><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table></div>')
            continue
        if re.match(r'^(- |\d+\. )', ln):
            ordered = bool(re.match(r'^\d+\. ', ln)); items = []
            while i < len(lines) and re.match(r'^(- |\d+\. )', lines[i]):
                items.append(re.sub(r'^(- |\d+\. )', '', lines[i])); i += 1
            tag = 'ol' if ordered else 'ul'
            out.append(f'<{tag}>' + ''.join(f'<li>{inline(x)}</li>' for x in items) + f'</{tag}>')
            continue
        para = []
        while i < len(lines) and lines[i].strip() and not re.match(r'^(#|> |\||- |\d+\. )', lines[i]):
            para.append(lines[i].strip()); i += 1
        out.append(f'<p>{inline(" ".join(para))}</p>')
    return '\n'.join(out), toc

def read(slug):
    raw = (SRC / f'{slug}.md').read_text()
    m = re.match(r'---\n(.*?)\n---\n', raw, re.S)
    meta = dict(l.split(': ', 1) for l in m.group(1).split('\n'))
    body = raw[m.end():]
    body = re.sub(r'^# .*\n', '', body.lstrip(), count=1)
    meta['slug'], meta['body'], meta['raw'] = slug, body, raw[m.end():].strip()
    meta['lede'] = re.search(r'^> (.*)$', body, re.M).group(1)
    return meta

# ---------------------------------------------------------------- page shell
ORG_BLOCK = re.search(r'<script type="application/ld\+json">\n\{\n  "@context": "https://schema.org",\n  "@type": "Organization".*?</script>',
                      (ROOT / 'privacy.html').read_text(), re.S).group(0)

CSS = (ROOT / 'legal' / 'subprocessors.html').read_text()
CSS = re.search(r'<style>(.*?)</style>', CSS, re.S).group(1)
CSS += """  .lede{font:400 19px/1.65 'Open Sauce One',sans-serif;color:#fff;max-width:760px;margin:0 0 8px}
  h3{font:700 18px/1.35 'Open Sauce One',sans-serif;margin:30px 0 10px}
  ol{padding-left:22px;margin:0 0 16px}
  th[scope=row]{background:transparent;color:#001538;white-space:normal}
  tbody tr:nth-child(even) th[scope=row]{background:#ECF0F3}
  .toc{border-left:2px solid #3F9EE8;padding:4px 0 4px 18px;margin:8px 0 36px}
  .toc p{margin:0 0 6px;font-weight:600;color:#fff}
  .toc a{text-decoration:none}
  .cards{list-style:none;padding:0;display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));max-width:none}
  .cards li{max-width:none;background:rgba(255,255,255,.04);border:1px solid rgba(180,180,180,.24);border-radius:2px;padding:24px}
  .cards a{color:#fff;text-decoration:none;font-weight:700;font-size:20px;line-height:1.3}
  .cards a:hover{color:#65B1ED}
  .cards .eyebrow{margin:0 0 12px}
  .cards p{margin:10px 0 0;font-size:15px}
  .next{margin-top:48px;padding-top:24px;border-top:1px solid rgba(180,180,180,.24)}
  .cta{display:inline-block;margin-top:8px;background:#FF5A13;color:#fff;font-weight:700;text-decoration:none;padding:14px 22px;border-radius:2px}
  .cta:hover{background:#e64f0f}
  nav.site{margin-left:auto;display:flex;gap:22px;font:600 14px/1 'Open Sauce One',sans-serif}
  nav.site a{color:#fff;text-decoration:none}
  nav.site a[aria-current]{color:#65B1ED}
  @media (max-width:700px){nav.site .opt{display:none}}
  mark.confirm{background:#FFD84D;color:#001538;font-weight:700;padding:0 4px;border-radius:2px}
"""

def nav(current):
    links = [('/solutions', 'Solutions', 'opt'), ('/glossary', 'Glossary', 'opt'),
             ('/insights', 'Insights', ''), ('/contact', 'Contact', '')]
    return '<nav class="site" aria-label="Main">' + ''.join(
        f'<a href="{h}" class="{c}"{" aria-current=\"page\"" if h == current else ""}>{t}</a>'.replace(' class=""', '')
        for h, t, c in links) + '</nav>'

FOOTER = ('<footer>© 2026 AeroStrat OÜ · Registry code 17638511 · Tallinn, Estonia · '
          '<a href="/insights">Insights</a> · <a href="/glossary">Glossary</a> · '
          '<a href="/privacy">Privacy notice</a> · <a href="/legal/subprocessors">Sub-processors</a></footer>')

def page(*, title, desc, path, og_type, jsonld, crumbs, body, current, og=OG):
    url = SITE + path
    t = html.escape(title); d = html.escape(desc)
    crumb_html = '<nav class="crumbs" aria-label="Breadcrumb">' + '<span aria-hidden="true">›</span>'.join(
        (f'<a href="{h}">{html.escape(n)}</a>' if h else f'<span aria-current="page">{html.escape(n)}</span>')
        for n, h in crumbs) + '</nav>'
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t} | AeroStrat</title>
<meta name="description" content="{d}">
<link rel="canonical" href="{url}">
<link rel="alternate" type="text/markdown" href="{url}.md">
<meta property="og:type" content="{og_type}">
<meta property="og:locale" content="en_GB">
<meta property="og:site_name" content="AeroStrat">
<meta property="og:title" content="{t}">
<meta property="og:description" content="{d}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{og}">
<meta property="og:image:alt" content="{t}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{t}">
<meta name="twitter:description" content="{d}">
<meta name="twitter:image" content="{og}">
<meta name="theme-color" content="#001538">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon-96.png" type="image/png" sizes="96x96">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="stylesheet" href="/css/fonts.css">
<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>
<style>{CSS}</style>
{ORG_BLOCK}
</head>
<body>
<header><a href="/" aria-label="AeroStrat home"><img src="/uploads/svg/aerostrat-lockup-tagline-white.svg?v=tm2" alt="AeroStrat" width="207" height="50"></a>{nav(current)}</header>
<main id="main">
  {crumb_html}
{body}
</main>
{FOOTER}
</body>
</html>
"""

def human(d):
    y, m, dd = map(int, d.split('-'))
    return f'{dd} {date(y, m, dd):%B} {y}'

def breadcrumb(items):
    return {'@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': k + 1, 'name': n, **({'item': SITE + h} if h else {})}
        for k, (n, h) in enumerate(items)]}

# ---------------------------------------------------------------- build
def main():
    arts = [read(s) for s in ORDER]
    OUT.mkdir(exist_ok=True)
    today = date.today().isoformat()

    for k, a in enumerate(arts):
        path = f"/insights/{a['slug']}"
        body_html, toc = md_to_html(a['body'])
        toc_html = '<nav class="toc" aria-label="On this page"><p>On this page</p><ul>' + ''.join(
            f'<li><a href="#{sid}">{html.escape(t)}</a></li>' for sid, t in toc if t != 'Sources') + '</ul></nav>'
        body_html = body_html.replace('</p>', '</p>\n' + toc_html, 1)  # TOC after the lede
        nxt = arts[(k + 1) % len(arts)]
        body = f"""  <p class="eyebrow">{html.escape(a['eyebrow'])}</p>
  <h1>{html.escape(a['title'])}</h1>
  <p class="meta">AeroStrat · Published {human(a['published'])} · Last reviewed {human(a.get('reviewed', a['published']))}</p>
  <article>
{body_html}
    <div class="next">
      <p>Next: <a href="/insights/{nxt['slug']}">{html.escape(nxt['title'])}</a></p>
      <p><a class="cta" href="/contact">Book a walkthrough on your own check forms</a></p>
    </div>
  </article>"""
        crumbs = [('Home', '/'), ('Insights', '/insights'), (a['title'], None)]
        jsonld = {'@context': 'https://schema.org', '@graph': [
            {'@type': 'Article', '@id': SITE + path + '#article', 'headline': a['title'],
             'description': a['description'], 'image': og_for(a['slug']), 'inLanguage': 'en-GB',
             'datePublished': a['published'], 'dateModified': a.get('reviewed', a['published']),
             'author': {'@id': SITE + '/#organization'}, 'publisher': {'@id': SITE + '/#organization'},
             'mainEntityOfPage': SITE + path, 'isPartOf': {'@id': SITE + '/insights#collection'}},
            breadcrumb([(n, h if h else path) for n, h in crumbs])]}
        (OUT / f"{a['slug']}.html").write_text(page(
            title=a['title'], desc=a['description'], path=path, og_type='article',
            jsonld=jsonld, crumbs=crumbs, body=body, current='/insights', og=og_for(a['slug'])))

    cards = ''.join(f"""<li><p class="eyebrow">{html.escape(a['eyebrow'])}</p><a href="/insights/{a['slug']}">{html.escape(a['title'])}</a><p>{html.escape(a['description'])}</p></li>""" for a in arts)
    body = f"""  <p class="eyebrow">Insights</p>
  <h1>Insights on EBT, CBTA and airline training</h1>
  <p class="lede">{html.escape(INDEX_DESC)} For short definitions, see the <a href="/glossary">EBT and CBTA glossary</a>.</p>
  <article style="max-width:none;margin-top:32px">
    <ul class="cards">{cards}</ul>
  </article>"""
    crumbs = [('Home', '/'), ('Insights', None)]
    jsonld = {'@context': 'https://schema.org', '@graph': [
        {'@type': 'CollectionPage', '@id': SITE + '/insights#collection', 'url': SITE + '/insights',
         'name': INDEX_TITLE, 'description': INDEX_DESC, 'inLanguage': 'en-GB',
         'publisher': {'@id': SITE + '/#organization'}, 'isPartOf': {'@id': SITE + '/#website'},
         'mainEntity': {'@type': 'ItemList', 'itemListElement': [
             {'@type': 'ListItem', 'position': k + 1, 'url': f"{SITE}/insights/{a['slug']}", 'name': a['title']}
             for k, a in enumerate(arts)]}},
        breadcrumb([('Home', '/'), ('Insights', '/insights')])]}
    (OUT / 'index.html').write_text(page(title=INDEX_TITLE, desc=INDEX_DESC, path='/insights',
                                         og_type='website', jsonld=jsonld, crumbs=crumbs, body=body,
                                         current='/insights', og=og_for('index')))
    index_md = f"# {INDEX_TITLE}\n\n> {INDEX_DESC}\n\nCanonical page: {SITE}/insights\n\n" + ''.join(
        f"- [{a['title']}]({SITE}/insights/{a['slug']}.md): {a['description']}\n" for a in arts)
    (SRC / 'index.md').write_text(index_md)

    # vercel.json
    vj = json.loads((ROOT / 'vercel.json').read_text())
    vj['rewrites'] = [r for r in vj['rewrites'] if not r['source'].startswith('/insights')]
    vj['headers'] = [h for h in vj['headers'] if not h['source'].startswith('/insights')]
    new_rw = [{'source': '/insights', 'destination': '/insights/index.html'},
              {'source': '/insights.md', 'destination': '/md/insights/index.md'}]
    new_h = [{'source': '/insights.md', 'headers': [
        {'key': 'Content-Type', 'value': 'text/markdown; charset=utf-8'},
        {'key': 'Link', 'value': f'<{SITE}/insights>; rel="canonical"'}]}]
    for a in arts:
        s = a['slug']
        new_rw += [{'source': f'/insights/{s}', 'destination': f'/insights/{s}.html'},
                   {'source': f'/insights/{s}.md', 'destination': f'/md/insights/{s}.md'}]
        new_h.append({'source': f'/insights/{s}.md', 'headers': [
            {'key': 'Content-Type', 'value': 'text/markdown; charset=utf-8'},
            {'key': 'Link', 'value': f'<{SITE}/insights/{s}>; rel="canonical"'}]})
    fav = next(k for k, r in enumerate(vj['rewrites']) if r['source'] == '/favicon.ico')
    vj['rewrites'][fav:fav] = new_rw
    catch = next(k for k, h in enumerate(vj['headers']) if h['source'] == '/md/(.*)')
    vj['headers'][catch:catch] = new_h
    (ROOT / 'vercel.json').write_text(json.dumps(vj, indent=2, ensure_ascii=False) + '\n')

    # sitemap
    sm = (ROOT / 'sitemap.xml').read_text()
    block = '  <!-- INSIGHTS:START -->\n' + f'  <url><loc>{SITE}/insights</loc><lastmod>{today}</lastmod><priority>0.7</priority></url>\n' + ''.join(
        f"  <url><loc>{SITE}/insights/{a['slug']}</loc><lastmod>{a.get('reviewed', a['published'])}</lastmod><priority>0.7</priority></url>\n"
        for a in arts) + '  <!-- INSIGHTS:END -->\n'
    sm = re.sub(r'  <!-- INSIGHTS:START -->.*?<!-- INSIGHTS:END -->\n', '', sm, flags=re.S)
    sm = sm.replace('</urlset>', block + '</urlset>')
    (ROOT / 'sitemap.xml').write_text(sm)

    # llms.txt
    lt = (ROOT / 'llms.txt').read_text()
    sec = '<!-- INSIGHTS:START -->\n## Insights\n\n' + ''.join(
        f"- [{a['title']}]({SITE}/insights/{a['slug']}.md): {a['description']}\n" for a in arts) + '<!-- INSIGHTS:END -->\n\n'
    lt = re.sub(r'<!-- INSIGHTS:START -->.*?<!-- INSIGHTS:END -->\n\n', '', lt, flags=re.S)
    lt = lt.replace('## Pages\n', sec + '## Pages\n', 1)
    (ROOT / 'llms.txt').write_text(lt)

    # llms-full.txt
    lf = (ROOT / 'llms-full.txt').read_text()
    lf = re.sub(r'\n<!-- INSIGHTS:START -->.*?<!-- INSIGHTS:END -->\n', '', lf, flags=re.S)
    lf = lf.rstrip('\n') + '\n\n<!-- INSIGHTS:START -->\n' + ''.join(
        f"\n---\n\n# {a['title']}\n\nCanonical page: {SITE}/insights/{a['slug']}\n\n{a['body'].strip()}\n" for a in arts) + '<!-- INSIGHTS:END -->\n'
    (ROOT / 'llms-full.txt').write_text(lf)
    conf = {a['slug']: a['raw'].count('[CONFIRM]') for a in arts if '[CONFIRM]' in a['raw']}
    print('built', len(arts), 'articles + index')
    if conf:
        print('WARNING: [CONFIRM] markers still present, do NOT publish to main1:', conf)

if __name__ == '__main__':
    main()
