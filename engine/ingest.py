"""ingest.py: turn any book or document into clean chapter text files. No AI model.

Usage: python ingest.py FILE OUTDIR [--mode technical|policy|report] [--private] [--title "..."]
                                    [--chapter-regex REGEX] [--target-words 9000]

Inputs:
  .pdf   with bookmarks (chapters from the outline) or without (headings found by font size);
         scanned PDFs (no text layer) are refused with a message
  .docx  Heading 1/2 styles (Title/Heading 1 = chapter)
  .epub  chapters in reading order (spine), HTML converted to text
  .md / .txt  '#' headings (or chunks if none)
Long chapters are split at section boundaries near --target-words; tiny ones are merged.
Pages: real PDF pages, or "virtual pages" (~400 words each) for other formats, marked [p. N].

Writes OUTDIR/text/chNN.md and OUTDIR/manifest.json (mode, private, page_kind, chapters, sections, words).
"""
import argparse, html, json, pathlib, re, sys, zipfile
from html.parser import HTMLParser

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from extract import clean  # same text cleaning as the original PDF extractor

VPAGE = 400  # words per virtual page

# ------------------------------------------------------------------ PDF
def pdf_units(path, chre):
    import fitz
    doc = fitz.open(path)
    sample = ''.join(doc[i].get_text() for i in range(min(doc.page_count, 12)))
    if len(sample.strip()) < 200:
        sys.exit('This PDF has no text layer (scanned). OCR it first (e.g. ocrmypdf) and run again.')
    toc = doc.get_toc()
    heads = []  # (level, title, page)
    if toc:
        lvl = next((e[0] for e in toc if chre.search(e[1])), None)
        if lvl is None:  # no 'Chapter N' entries: use the top level, skipping front matter
            lvl = min(e[0] for e in toc)
        heads = [(1 if e[0] == lvl else 2, e[1].strip(), e[2]) for e in toc if e[0] in (lvl, lvl + 1)]
        tops = [h for h in heads if h[0] == 1]
        if chre.pattern and any(chre.search(t) for _, t, _ in tops):
            keep, cur = [], False
            for h in heads:          # keep only chapter entries and their sections (drop cover, index, parts)
                if h[0] == 1:
                    cur = bool(chre.search(h[1]));
                if cur: keep.append(h)
            heads = keep
        source = 'bookmarks'
    else:
        heads = pdf_font_headings(doc)
        source = 'font sizes'
    pages = [doc[i].get_text() for i in range(doc.page_count)]
    return heads, pages, source

def pdf_font_headings(doc):
    from collections import Counter
    lines, sizes = [], Counter()
    for pno in range(doc.page_count):
        for b in doc[pno].get_text('dict')['blocks']:
            for l in b.get('lines', []):
                t = ''.join(s['text'] for s in l['spans']).strip()
                if not t: continue
                sz = round(max(s['size'] for s in l['spans']), 1)
                bold = any(s['flags'] & 16 for s in l['spans'])
                sizes[sz] += len(t)
                lines.append((pno + 1, sz, bold, t))
    body = sizes.most_common(1)[0][0]
    cand = [(p, sz, t) for p, sz, b, t in lines
            if sz >= body * 1.25 and 3 <= len(t) <= 90 and not re.fullmatch(r'[\d\s.ivxlc]+', t, re.I)]
    levels = sorted({sz for _, sz, _ in cand}, reverse=True)
    pick = None
    for sz in levels:                         # largest size that starts chapters on 3-40 different pages
        n = len({p for p, s, _ in cand if s >= sz})
        if 3 <= n <= 40:
            pick = sz; break
    if pick is None:
        return []
    heads, seen = [], set()
    for p, sz, t in cand:
        lvl = 1 if sz >= pick else (2 if sz >= body * 1.25 else None)
        key = (p, t)
        if lvl and key not in seen:
            seen.add(key); heads.append((lvl, t, p))
    # merge multi-line titles on the same page
    merged = []
    for h in heads:
        if merged and merged[-1][0] == h[0] == 1 and merged[-1][2] == h[2] and not re.match(r'\d+(\.\d+)*\.?\s', h[1]):
            merged[-1] = (1, merged[-1][1] + ' ' + h[1], h[2])
        else:
            merged.append(h)
    return merged

def pdf_chapters(heads, pages):
    chs = []
    tops = [i for i, h in enumerate(heads) if h[0] == 1]
    for k, i in enumerate(tops):
        start = heads[i][2]
        end = (heads[tops[k + 1]][2] - 1) if k + 1 < len(tops) else len(pages)
        secs = [h for h in heads[i + 1:(tops[k + 1] if k + 1 < len(tops) else len(heads))] if h[0] == 2]
        by_page = {}
        for _, t, p in secs: by_page.setdefault(p, []).append(t)
        buf, stop = [], False
        for p in range(start, max(start, end) + 1):
            raw = pages[p - 1]
            for t in by_page.get(p, []): buf.append(f'\n## {t} (p. {p})\n')
            m = re.search(r'(?m)^\s*(References|Bibliography)\s*$', raw)
            if m or re.match(r'\s*\[1\]\s', raw):
                buf.append(clean(raw[:m.start() if m else 0])); stop = True; break
            buf.append(f'[p. {p}]\n' + clean(raw))
        chs.append({'title': heads[i][1], 'pages': [start, max(start, end)], 'sections': [t for _, t, _ in secs], 'body': '\n'.join(buf)})
    return chs

# ------------------------------------------------------------------ DOCX / EPUB / MD -> (level, title, text) blocks
def docx_blocks(path):
    """Paragraphs and table rows in true document order; heading level from the style."""
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    d = docx.Document(path)
    out = []
    def walk(el_parent, parent):
        for el in el_parent.iterchildren():
            tag = el.tag.rsplit('}', 1)[-1]
            if tag == 'p':
                p = Paragraph(el, parent); t = p.text.strip()
                if not t: continue
                st = (p.style.name if p.style is not None else '').lower()
                m = re.match(r'heading (\d)', st)
                out.append((1 if st == 'title' else (int(m.group(1)) if m else 0), t))
            elif tag == 'tbl':
                tb = Table(el, parent)
                for row in tb.rows:
                    cells, seen = [], set()
                    for c in row.cells:
                        if id(c._tc) in seen: continue
                        seen.add(id(c._tc)); cells.append(re.sub(r'\s+', ' ', c.text).strip())
                    t = ' | '.join(cells)
                    if t.strip(' |'): out.append((0, t))
            elif tag == 'sdt':
                for sub in el.iter():
                    if sub.tag.rsplit('}', 1)[-1] == 'sdtContent': walk(sub, parent); break
    walk(d.element.body, d)
    return out

class _H(HTMLParser):
    def __init__(self):
        super().__init__(); self.out = []; self.cur = []; self.lvl = 0; self.skip = 0
    def handle_starttag(self, tag, a):
        if tag in ('script', 'style'): self.skip += 1
        if re.fullmatch(r'h[1-3]', tag): self.flush(); self.lvl = int(tag[1])
        if tag in ('p', 'div', 'li', 'br', 'tr'): self.flush()
    def handle_endtag(self, tag):
        if tag in ('script', 'style'): self.skip -= 1
        if re.fullmatch(r'h[1-3]', tag) or tag in ('p', 'div', 'li', 'tr'): self.flush()
    def handle_data(self, d):
        if not self.skip: self.cur.append(d)
    def flush(self):
        t = re.sub(r'\s+', ' ', ''.join(self.cur)).strip()
        if t: self.out.append((self.lvl, t))
        self.cur = []; self.lvl = 0

def epub_blocks(path):
    z = zipfile.ZipFile(path)
    cont = z.read('META-INF/container.xml').decode('utf-8', 'replace')
    opf = re.search(r'full-path="([^"]+)"', cont).group(1)
    base = opf.rsplit('/', 1)[0] + '/' if '/' in opf else ''
    o = z.read(opf).decode('utf-8', 'replace')
    items = dict(re.findall(r'<item[^>]*?id="([^"]+)"[^>]*?href="([^"]+)"', o))
    items.update({i: h for h, i in re.findall(r'<item[^>]*?href="([^"]+)"[^>]*?id="([^"]+)"', o)})
    out = []
    for idref in re.findall(r'<itemref[^>]*idref="([^"]+)"', o):
        href = items.get(idref)
        if not href or not href.lower().endswith(('html', 'htm', 'xhtml')): continue
        try: raw = z.read(base + html.unescape(href)).decode('utf-8', 'replace')
        except KeyError: continue
        h = _H(); h.feed(raw); h.flush()
        if h.out and h.out[0][0] == 0:     # a spine file without its own heading starts a new unit anyway
            h.out.insert(0, (1, f'Part {len([x for x in out if x[0] == 1]) + 1}'))
        out += h.out
    return out

def md_blocks(path):
    out = []
    for para in re.split(r'\n\s*\n', pathlib.Path(path).read_text(encoding='utf-8', errors='replace')):
        for line in para.splitlines():
            m = re.match(r'^(#{1,3})\s+(.*)', line.strip())
            if m: out.append((len(m.group(1)), m.group(2).strip()))
        body = '\n'.join(l for l in para.splitlines() if not re.match(r'^\s*#{1,3}\s', l)).strip()
        if body: out.append((0, re.sub(r'\s+', ' ', body)))
    return out

def blocks_chapters(blocks):
    """Group (level, text) blocks into chapters at the top heading level present; virtual pages every VPAGE words."""
    lv = [l for l, _ in blocks if l]
    top = None
    for cand in sorted(set(lv)):                 # first level giving 3-60 headings (skips a lone document title)
        if 3 <= lv.count(cand) <= 60:
            top = cand; break
    if top is None and lv:
        top = min(lv)
    chs, cur, words, vp = [], None, 0, 1
    for l, t in blocks:
        if top is not None and l == top:
            cur = {'title': t, 'sections': [], 'parts': [f'[p. {vp}]'], 'start': vp}; chs.append(cur); continue
        if cur is None:
            cur = {'title': 'Introduction', 'sections': [], 'parts': [f'[p. {vp}]'], 'start': vp}; chs.append(cur)
        if l and l > (top or 0):
            cur['sections'].append(t); cur['parts'].append(f'\n## {t} (p. {vp})\n')
        else:
            cur['parts'].append(t)
            words += len(t.split())
            if words >= VPAGE * vp:
                vp += 1; cur['parts'].append(f'[p. {vp}]')
        cur['end'] = vp
    for c in chs:
        c['pages'] = [c['start'], c.get('end', c['start'])]; c['body'] = '\n'.join(c.pop('parts'))
    return chs

# ------------------------------------------------------------------ split / merge to a study-sized unit
def resize(chs, target):
    out = []
    for c in chs:
        w = len(c['body'].split())
        if w > target * 1.8 and '\n## ' in c['body']:
            parts = re.split(r'(?=\n## )', c['body'])
            buf, n, k = [], 0, 1
            for p in parts:
                buf.append(p); n += len(p.split())
                if n >= target:
                    out.append(dict(c, title=f"{c['title']} (part {k})", body=''.join(buf))); buf, n, k = [], 0, k + 1
            if buf:
                if n < target * 0.35 and out and out[-1]['title'].startswith(c['title']):
                    out[-1]['body'] += ''.join(buf)
                else:
                    out.append(dict(c, title=f"{c['title']} (part {k})" if k > 1 else c['title'], body=''.join(buf)))
        elif out and w < 600:
            out[-1]['body'] += '\n\n# ' + c['title'] + '\n' + c['body']; out[-1]['pages'][1] = c['pages'][1]
        else:
            out.append(c)
    for c in out:  # recompute page range from the markers actually in the body
        ps = [int(x) for x in re.findall(r'\[p\. (\d+)\]', c['body'])]
        if ps: c['pages'] = [min(ps), max(ps)]
    return out

def guess_mode(text):
    t = text.lower()
    score = {
        'policy': sum(t.count(w) for w in ('tender', 'bidder', 'eligibility', 'shall be', 'rfp', 'scheme', 'guideline', 'clause', 'procurement', 'annexure', 'ministry', 'concept note', 'government', 'stakeholder', 'approval', 'department', 'mission')),
        'report': sum(t.count(w) for w in ('abstract', 'methodology', 'findings', 'we found', 'respondents', 'survey', 'recommendation', 'research', 'evidence', 'analysis', 'study')),
        'technical': sum(t.count(w) for w in ('algorithm', 'database', 'function()', 'latency', 'replica', 'query', 'node', 'compiler', 'thread', 'byte')),
    }
    return max(score, key=score.get)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('file'); ap.add_argument('outdir')
    ap.add_argument('--mode', choices=['technical', 'policy', 'report'])
    ap.add_argument('--private', action='store_true', help='work/confidential document: never published')
    ap.add_argument('--title'); ap.add_argument('--chapter-regex', default=r'^(Chapter|CHAPTER)\s+\d+|^\d+\.\s')
    ap.add_argument('--target-words', type=int, default=9000)
    a = ap.parse_args()
    try: sys.stdout.reconfigure(encoding='utf-8')
    except Exception: pass
    f = pathlib.Path(a.file); ext = f.suffix.lower()
    chre = re.compile(a.chapter_regex)
    if ext == '.pdf':
        heads, pages, source = pdf_units(str(f), chre)
        if heads:
            chs = pdf_chapters(heads, pages)
        else:
            source = 'chunks (no headings found)'
            chs = blocks_chapters([(0, f'[p. {i + 1}] ' + clean(p)) for i, p in enumerate(pages)])
            for c in chs:   # real page markers already inside the text
                c['body'] = re.sub(r'^\[p\. \d+\]\n?', '', c['body'], count=1)
        page_kind = 'pdf'
    elif ext == '.docx':
        chs, source, page_kind = blocks_chapters(docx_blocks(str(f))), 'heading styles', 'virtual'
    elif ext == '.epub':
        chs, source, page_kind = blocks_chapters(epub_blocks(str(f))), 'epub spine', 'virtual'
    elif ext in ('.md', '.txt'):
        chs, source, page_kind = blocks_chapters(md_blocks(str(f))), 'markdown headings', 'virtual'
    else:
        sys.exit(f'Unsupported: {ext}. Use .pdf, .docx, .epub, .md or .txt (convert .doc/.pptx with doc2pdf first).')
    if not chs:
        sys.exit('No text found.')
    if len(chs) == 1 and len(chs[0]['body'].split()) > a.target_words * 1.8 and '\n## ' not in chs[0]['body']:
        # one huge unit with no sections: cut at virtual/real page markers
        body, parts, n, buf = chs[0]['body'], [], 0, []
        for piece in re.split(r'(?=\[p\. \d+\])', body):
            buf.append(piece); n += len(piece.split())
            if n >= a.target_words: parts.append(''.join(buf)); buf, n = [], 0
        if buf: parts.append(''.join(buf))
        chs = [dict(chs[0], title=f"{chs[0]['title']} ({i + 1}/{len(parts)})", body=p) for i, p in enumerate(parts)]
    chs = resize(chs, a.target_words)
    out = pathlib.Path(a.outdir); (out / 'text').mkdir(parents=True, exist_ok=True)
    for old in (out / 'text').glob('ch*.md'): old.unlink()
    alltext = ' '.join(c['body'] for c in chs)
    man = {'book': f.name, 'title': a.title or f.stem.replace('_', ' ').replace('-', ' ').strip(),
           'mode': a.mode or guess_mode(alltext[:400000]), 'private': a.private, 'page_kind': page_kind,
           'source': source, 'chapters': []}
    for n, c in enumerate(chs, 1):
        cid = f'ch{n:02d}'
        text = f"# {c['title']} (pp. {c['pages'][0]}-{c['pages'][1]})\n" + c['body']
        (out / 'text' / f'{cid}.md').write_text(text, encoding='utf-8')
        man['chapters'].append({'n': n, 'id': cid, 'title': c['title'], 'part': None, 'pages': c['pages'],
                                'words': len(text.split()), 'sections': c.get('sections', [])[:40]})
    (out / 'manifest.json').write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding='utf-8')
    print(f"Source: {f.name}  ({source}; pages: {page_kind})  mode guess: {man['mode']}  private: {a.private}")
    for c in man['chapters']:
        print(f"  {c['id']}  p.{c['pages'][0]:>4}-{c['pages'][1]:<4} {c['words']:>6} words  {c['title'][:80]}")
    print(f"{len(chs)} units, {sum(c['words'] for c in man['chapters'])} words -> {out}")

if __name__ == '__main__':
    main()
