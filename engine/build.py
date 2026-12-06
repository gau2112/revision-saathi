"""build.py: build the offline revision app, a printable quick-revision sheet and an Anki deck
from whatever content/chNN.json packs exist. No AI model. Re-run after each new chapter.

Usage: python build.py BOOKDIR [--name "Short book name"]

Writes BOOKDIR/site/:
  revision.html        offline study app (phone + laptop): walkthrough, flashcards with spaced repetition,
                       exercises, quiz, terms, quick revision, interview questions; progress kept in the browser
  quick-revision.html  print-friendly A4 sheet (white, little ink): big idea + quick revision + terms per chapter
  anki.apkg            Anki deck (needs `pip install genanki`), else anki-basic.tsv and anki-cloze.tsv
"""
import argparse, base64, hashlib, html, json, pathlib, re, sys

def cid(ch, card):
    t = card.get('front') or card.get('text') or ''
    return ch + '-' + hashlib.md5(t.encode('utf-8')).hexdigest()[:10]

def load(bd):
    man = json.loads((bd / 'manifest.json').read_text(encoding='utf-8'))
    packs = {}
    priv = bd / 'private'; priv.mkdir(exist_ok=True)
    for f in sorted((bd / 'content').glob('ch*.json')):
        try:
            p = json.loads(f.read_text(encoding='utf-8'))
        except Exception as e:
            print(f'skipped {f.name}: {e}'); continue
        # my_project is private (own-project context): keep it out of content/ (committed) and in private/ (git-ignored)
        if 'my_project' in p:
            (priv / f.name).write_text(json.dumps({'my_project': p.pop('my_project')}, indent=1, ensure_ascii=False), encoding='utf-8')
            f.write_text(json.dumps(p, indent=1, ensure_ascii=False), encoding='utf-8')
            print(f'moved my_project of {f.stem} to private/')
        pf = priv / f.name
        if pf.exists():
            p['my_project'] = json.loads(pf.read_text(encoding='utf-8')).get('my_project', [])
        packs[f.stem] = p
    for k, p in packs.items():
        for c in p.get('cards', []):
            c['id'] = cid(k, c)
    return man, packs

def anki(bd, name, packs, out):
    try:
        import genanki
    except ImportError:
        b = ['#separator:tab', '#html:true', '#tags column:3']
        z = ['#separator:tab', '#html:true', '#tags column:3']
        for k, p in packs.items():
            for c in p.get('cards', []):
                tag = f"{k} {re.sub(r'[^A-Za-z0-9_-]', '_', c.get('tag', ''))}".strip()
                if c['type'] == 'cloze':
                    z.append(f"{c['text']}\t{c.get('extra', '')} (p. {c.get('page')})\t{tag}")
                else:
                    b.append(f"{c['front']}\t{c['back']} (p. {c.get('page')})\t{tag}")
        (out / 'anki-basic.tsv').write_text('\n'.join(b), encoding='utf-8')
        (out / 'anki-cloze.tsv').write_text('\n'.join(z), encoding='utf-8')
        return 'anki-basic.tsv + anki-cloze.tsv (install genanki for a .apkg)'
    seed = int(hashlib.md5(name.encode()).hexdigest()[:8], 16)
    css = '.card{font-family:Segoe UI,Arial;font-size:19px;line-height:1.45;max-width:640px;margin:auto;text-align:left}.pg{color:#888;font-size:13px}.cloze{font-weight:700;color:#1f5fbf}'
    basic = genanki.Model(seed + 1, f'{name} basic', fields=[{'name': 'Front'}, {'name': 'Back'}, {'name': 'Page'}],
                          templates=[{'name': 'Card', 'qfmt': '{{Front}}', 'afmt': '{{FrontSide}}<hr id=answer>{{Back}}<div class=pg>p. {{Page}}</div>'}], css=css)
    cloze = genanki.Model(seed + 2, f'{name} cloze', model_type=genanki.Model.CLOZE,
                          fields=[{'name': 'Text'}, {'name': 'Extra'}, {'name': 'Page'}],
                          templates=[{'name': 'Cloze', 'qfmt': '{{cloze:Text}}', 'afmt': '{{cloze:Text}}<br>{{Extra}}<div class=pg>p. {{Page}}</div>'}], css=css)
    decks = []
    for k, p in packs.items():
        dk = genanki.Deck(seed + 100 + int(k[2:]), f"{name}::{k.upper()} {p.get('title', '')}")
        for c in p.get('cards', []):
            tags = [k] + ([re.sub(r'[^A-Za-z0-9_-]', '_', c['tag'])] if c.get('tag') else [])
            if c['type'] == 'cloze':
                n = genanki.Note(model=cloze, fields=[c['text'], c.get('extra', ''), str(c.get('page', ''))], tags=tags, guid=c['id'])
            else:
                n = genanki.Note(model=basic, fields=[c['front'], c['back'], str(c.get('page', ''))], tags=tags, guid=c['id'])
            dk.add_note(n)
        decks.append(dk)
    genanki.Package(decks).write_to_file(str(out / 'anki.apkg'))
    return 'anki.apkg'

def quick_sheet(name, man, packs):
    e = html.escape
    body = ''
    for ch in man['chapters']:
        p = packs.get(ch['id'])
        if not p: continue
        terms = ''.join(f"<tr><td>{e(t['term'])}</td><td>{e(t['meaning'])}</td></tr>" for t in p.get('terms', []))
        body += (f"<section><h2>{e(ch['title'])} <span>pp. {ch['pages'][0]}-{ch['pages'][1]}</span></h2>"
                 f"<p class=big>{e(p.get('big_idea', ''))}</p><ul>" + ''.join(f'<li>{e(x)}</li>' for x in p.get('quick_revision', [])) +
                 f"</ul><table>{terms}</table>" +
                 (('<h3>Q&amp;A (senior)</h3><table>' + ''.join(f"<tr><td>{e(x['q'])}</td><td>{e(x['a'])}</td></tr>" for x in p.get('qa', []) if x.get('level') == 'senior') + '</table>')
                  if any(x.get('level') == 'senior' for x in p.get('qa', [])) else '') + "</section>")
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{e(name)}: quick revision</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><style>
@page{{size:A4;margin:14mm 13mm}} body{{font:9.6pt/1.45 "Segoe UI",Arial,sans-serif;color:#1b1b1a;background:#fff;max-width:820px;margin:0 auto;padding:12px}}
h1{{font-size:15pt;color:#1f3a5f;margin:0 0 6pt}} h2{{font-size:11.5pt;color:#1f3a5f;border-bottom:.6pt solid #ccc;padding-bottom:2pt;margin:12pt 0 5pt;break-after:avoid}}
h2 span{{font-weight:400;color:#888;font-size:8.5pt}} .big{{font-style:italic;margin:0 0 4pt}} ul{{margin:0 0 5pt 14pt;padding:0}} li{{margin:0 0 1.5pt}}
table{{border-collapse:collapse;width:100%;font-size:8.6pt}} td{{border-top:.5pt solid #e3e3e3;padding:2pt 4pt;vertical-align:top}} td:first-child{{width:24%;font-weight:600}}
section{{break-inside:auto}}</style></head><body><h1>{e(name)}: quick revision</h1>{body}</body></html>'''

APP = (pathlib.Path(__file__).resolve().parent / 'app_template.html').read_text(encoding='utf-8')
APP = APP.replace('__SYNC__', (pathlib.Path(__file__).resolve().parent / 'saathi-sync.js').read_text(encoding='utf-8'))  # progress sync (gau2112/saathi-progress)
FONT = base64.b64encode((pathlib.Path(__file__).resolve().parent / 'fonts' / 'Inter-latin.woff2').read_bytes()).decode()
APP = APP.replace('__FONT__', FONT)

ICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#1f5fbf"/>'
        '<path d="M16 18h13a6 6 0 0 1 6 6v24a5 5 0 0 0-5-5H16z" fill="#fff"/><path d="M48 18H35a6 6 0 0 0-6 6v24a5 5 0 0 1 5-5h14z" fill="#cfe0ff"/></svg>')

def pwa(d, name, slug, version):
    """Installable, offline app: manifest + service worker + icon next to index.html."""
    (d / 'icon.svg').write_text(ICON, encoding='utf-8')
    (d / 'manifest.webmanifest').write_text(json.dumps({
        'name': name, 'short_name': name[:24], 'start_url': './', 'scope': './', 'display': 'standalone',
        'background_color': '#f7f6f2', 'theme_color': '#1f5fbf',
        'icons': [{'src': 'icon.svg', 'sizes': 'any', 'type': 'image/svg+xml', 'purpose': 'any maskable'}]}, indent=1), encoding='utf-8')
    (d / 'sw.js').write_text(f"""const C='rs-{slug}-{version}';
self.addEventListener('install',e=>{{e.waitUntil(caches.open(C).then(c=>c.addAll(['./','./index.html','./quick-revision.html','./manifest.webmanifest','./icon.svg'])));self.skipWaiting()}});
self.addEventListener('activate',e=>{{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==C).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))}});
self.addEventListener('fetch',e=>{{if(e.request.method!=='GET')return;e.respondWith(fetch(e.request).then(r=>{{const cp=r.clone();caches.open(C).then(c=>c.put(e.request,cp));return r}}).catch(()=>caches.match(e.request).then(r=>r||caches.match('./index.html'))))}});
""", encoding='utf-8')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('bookdir'); ap.add_argument('--name')
    ap.add_argument('--public', metavar='DIR', help='also write a public copy (no my_project, noindex) to DIR, e.g. the repo docs/ folder')
    a = ap.parse_args()
    try: sys.stdout.reconfigure(encoding='utf-8')
    except Exception: pass
    bd = pathlib.Path(a.bookdir)
    man, packs = load(bd)
    if not packs: sys.exit('No content/chNN.json packs yet.')
    name = a.name or re.sub(r'\s+', ' ', man['title']).title()
    out = bd / 'site'; out.mkdir(exist_ok=True)
    data = {'title': name, 'slug': re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-'),
            'mode': man.get('mode', 'technical'), 'page_kind': man.get('page_kind', 'pdf'),
            'chapters': [{'id': c['id'], 'title': c['title'], 'part': c.get('part'), 'pages': c['pages']} for c in man['chapters']],
            'packs': packs}
    page = lambda d, robots: APP.replace('__TITLE__', html.escape(name)).replace('__ROBOTS__', robots).replace('__DATA__', json.dumps(d, ensure_ascii=False).replace('</', '<\\/'))
    (out / 'revision.html').write_text(page(data, ''), encoding='utf-8')
    if a.public and man.get('private'):
        sys.exit('This document is marked private in manifest.json: no public build. Remove --public.')
    if a.public:
        import copy
        pub = copy.deepcopy(data); pub['public'] = True
        for pk in pub['packs'].values():
            pk.pop('my_project', None)
        pd = pathlib.Path(a.public); pd.mkdir(parents=True, exist_ok=True)
        (pd / 'index.html').write_text(page(pub, '<meta name="robots" content="noindex,nofollow">'), encoding='utf-8')
        (pd / 'quick-revision.html').write_text(quick_sheet(name, man, packs), encoding='utf-8')
        pwa(pd, name, data['slug'], hashlib.md5(json.dumps(pub, sort_keys=True).encode()).hexdigest()[:8])
        print(f'Public copy (no my_project): {pd / "index.html"}')
    (out / 'quick-revision.html').write_text(quick_sheet(name, man, packs), encoding='utf-8')
    deck = anki(bd, name, packs, out)
    n = sum(len(p.get('cards', [])) for p in packs.values())
    print(f"{len(packs)}/{len(man['chapters'])} chapters, {n} cards")
    print(f"App:   {out / 'revision.html'}\nSheet: {out / 'quick-revision.html'}\nAnki:  {out / deck}")

if __name__ == '__main__':
    main()
