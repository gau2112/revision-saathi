"""extract.py: split a book PDF into clean chapter text files using its table of contents. No AI model.

Usage: python extract.py BOOK.pdf OUTDIR [--chapter-regex REGEX] [--keep-references]

Writes OUTDIR/text/chNN.md (sections as '## Title (p. N)', reference lists dropped,
hyphenated line breaks joined) and OUTDIR/manifest.json (chapters, parts, sections, pages, words).
Pages are the PDF's own page numbers (what a PDF viewer shows), as in the book's bookmarks.
"""
import argparse, json, pathlib, re, sys
import fitz

def clean(text):
    text = text.replace('­', '')
    text = re.sub(r'([A-Za-z])[‐\-]\n([a-z])', r'\1\2', text)   # pat‐\nterns -> patterns
    text = text.replace('‐', '-')
    lines, out, skip = text.split('\n'), [], False
    for ln in lines:
        s = ln.strip()
        if skip:
            skip = False
            continue
        if s == '|':                                              # running head: '|' then the head text
            skip = True
            continue
        if re.fullmatch(r'\d{1,4}', s) or re.fullmatch(r'\d{1,4}\s*\|\s*.*|.*\|\s*\d{1,4}', s):
            continue                                              # page numbers / running heads
        out.append(s)
    text = '\n'.join(out)
    text = re.sub(r'(?<![.:?!"”)\]])\n(?=[a-z(“"])', ' ', text)     # rejoin wrapped lines inside sentences
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pdf'); ap.add_argument('outdir')
    ap.add_argument('--chapter-regex', default=r'^(Chapter|CHAPTER)\s+\d+|^\d+\.\s')
    ap.add_argument('--keep-references', action='store_true')
    a = ap.parse_args()
    try: sys.stdout.reconfigure(encoding='utf-8')
    except Exception: pass
    doc = fitz.open(a.pdf)
    toc = doc.get_toc()
    if not toc:
        sys.exit('This PDF has no bookmarks. Give the chapter start pages by hand (not yet supported) or add bookmarks.')
    chre = re.compile(a.chapter_regex)
    # chapter level = level of the first entry that matches the regex
    lvl = next((e[0] for e in toc if chre.search(e[1])), None)
    if lvl is None:
        sys.exit('No chapter entries matched --chapter-regex. Top entries: ' + '; '.join(e[1] for e in toc[:15]))
    tops = [(i, e) for i, e in enumerate(toc) if e[0] <= lvl]
    chapters, part = [], None
    for k, (i, e) in enumerate(tops):
        title, start = e[1].strip(), e[2]
        nxt = tops[k + 1][1][2] if k + 1 < len(tops) else doc.page_count + 1
        if e[0] == lvl and chre.search(title):
            secs = []
            j = i + 1
            while j < len(toc) and toc[j][0] > lvl:
                secs.append({'title': toc[j][1].strip(), 'page': toc[j][2], 'level': toc[j][0] - lvl})
                j += 1
            chapters.append({'title': title, 'start': start, 'end': max(start, nxt - 1), 'part': part, 'sections': secs})
        elif re.match(r'^(Part|PART)\b', title):
            part = title
    out = pathlib.Path(a.outdir); (out / 'text').mkdir(parents=True, exist_ok=True)
    man = {'book': pathlib.Path(a.pdf).name, 'title': doc.metadata.get('title') or pathlib.Path(a.pdf).stem,
           'pages': doc.page_count, 'chapters': []}
    for n, ch in enumerate(chapters, 1):
        heads = {}
        for s in ch['sections']:
            heads.setdefault(s['page'], []).append(s)
        buf = [f"# {ch['title']} (pp. {ch['start']}-{ch['end']})"]
        stop = False
        for p in range(ch['start'], ch['end'] + 1):
            raw = doc[p - 1].get_text()
            for s in heads.get(p, []):
                # place the section marker; text order within the page is close enough for study use
                buf.append(f"\n{'##' if s['level'] == 1 else '###'} {s['title']} (p. {p})\n")
            if not a.keep_references:
                m = re.search(r'(?m)^\s*(References|Bibliography|Notes)\s*$', raw)
                if m or re.match(r'\s*\[1\]\s', raw):
                    cut = m.start() if m else 0
                    buf.append(clean(raw[:cut])); stop = True; break
            buf.append(f'[p. {p}]\n' + clean(raw))
        text = '\n'.join(buf)
        f = out / 'text' / f'ch{n:02d}.md'
        f.write_text(text, encoding='utf-8')
        words = len(text.split())
        man['chapters'].append({'n': n, 'id': f'ch{n:02d}', 'title': ch['title'], 'part': ch['part'],
                                'pages': [ch['start'], ch['end']], 'words': words, 'refs_dropped': stop,
                                'sections': [s['title'] for s in ch['sections'] if s['level'] == 1]})
        print(f"ch{n:02d}  pp.{ch['start']:>4}-{ch['end']:<4} {words:>6} words  {ch['title']}")
    (out / 'manifest.json').write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding='utf-8')
    print(f"{len(chapters)} chapters -> {out / 'text'}; total {sum(c['words'] for c in man['chapters'])} words")

if __name__ == '__main__':
    main()
