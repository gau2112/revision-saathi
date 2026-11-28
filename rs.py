"""rs.py: Revision Saathi in one command. Scripts only; the chapter writer is one AI agent launched by Claude.

  python rs.py new FILE [--slug S] [--title T] [--mode technical|policy|report] [--private] [--target-words N]
        split the book/document into chapters and set up books/<slug>/ (shows the chapter list for approval)
  python rs.py next SLUG
        print the prompt for the next 'todo' chapter (Claude gives it to ONE revision-writer agent)
  python rs.py finish SLUG CHID
        validate (+ run hands-on code), build app/Anki/print sheet, public copy (unless private),
        update PROGRESS.md and the site index, leak-check, commit and push
  python rs.py status
        all books and their progress
  python rs.py rebuild [-m "message"]
        re-render every book with the current app template (after a UI change), commit and push
"""
import argparse, datetime, json, pathlib, re, shutil, subprocess, sys

R = pathlib.Path(__file__).resolve().parent
BOOKS, DOCS, ENG = R / 'books', R / 'docs', R / 'engine'
PY = sys.executable

def run(args, check=True):
    print('$ ' + ' '.join(str(a) for a in args))
    r = subprocess.run([str(a) for a in args], cwd=R, text=True, encoding='utf-8', errors='replace')
    if check and r.returncode != 0:
        sys.exit(f'stopped: {args[1] if len(args) > 1 else args[0]} exited with {r.returncode}')
    return r.returncode

def man(slug):
    return json.loads((BOOKS / slug / 'manifest.json').read_text(encoding='utf-8'))

def slugify(s):
    s = re.sub(r'\(.*?\)|\[.*?\]', '', s)
    words = re.findall(r'[A-Za-z0-9]+', s)
    stop = {'the', 'a', 'an', 'of', 'and', 'for', 'to', 'in', 'on', 'media', 'oreilly', 'reilly', 'o'}
    keep = [w.lower() for w in words if w.lower() not in stop][:5]
    return '-'.join(keep) or 'book'

def progress_lines(slug):
    p = BOOKS / slug / 'PROGRESS.md'
    return p.read_text(encoding='utf-8').splitlines() if p.exists() else []

def cmd_new(a):
    f = pathlib.Path(a.file)
    if not f.exists(): sys.exit(f'not found: {f}')
    slug = a.slug or slugify(f.stem)
    if a.private and not slug.startswith('private-'):
        slug = 'private-' + slug          # books/private-*/ is git-ignored by one pattern (no names in .gitignore)
    bd = BOOKS / slug
    args = [PY, ENG / 'ingest.py', f, bd, '--target-words', a.target_words]
    if a.mode: args += ['--mode', a.mode]
    if a.private: args += ['--private']
    if a.title: args += ['--title', a.title]
    run(args)
    m = man(slug)
    brief = BOOKS / 'ddia' / 'case-brief.md'
    if m['mode'] == 'technical' and brief.exists() and not (bd / 'case-brief.md').exists():
        shutil.copy(brief, bd / 'case-brief.md')
    lines = [f"# Progress: {m['title']}", '', f"Mode: {m['mode']} · private: {m['private']} · source: {m['book']}",
             'Learner goal: know it end to end; senior digital-platform consultant (India). Edit this line if the goal differs.',
             'Order: in sequence, one chapter per run.', '']
    lines += [f"{c['id']} | {c['title']} | pp. {c['pages'][0]}-{c['pages'][1]} | {c['words']} words | status: todo" for c in m['chapters']]
    (bd / 'PROGRESS.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(f"\nBook '{slug}' ready: {len(m['chapters'])} chapters, mode {m['mode']}, private {m['private']}.")
    print("Check the list above. Wrong mode? re-run with --mode. Then: python rs.py next " + slug)

def cmd_next(a):
    bd = BOOKS / a.slug; m = man(a.slug)
    todo = [l.split(' | ')[0] for l in progress_lines(a.slug) if l.startswith('ch') and 'status: todo' in l]
    if not todo: print('All chapters done.'); return
    cid = todo[0]; ch = next(c for c in m['chapters'] if c['id'] == cid)
    goal = next((l for l in progress_lines(a.slug) if l.startswith('Learner goal')), '')
    mode = m.get('mode', 'technical')
    extra = {'technical': '3 hands-on stdlib-Python programs (run each), real_world 5-8 items across >= 4 dimensions'
                          + (f'; "Large government portal" items take inspiration from {bd / "case-brief.md"} (generic; never name a real project, organisation or vendor)' if (bd / 'case-brief.md').exists() else ''),
             'policy': 'NO hands-on code; add clauses, risks, ambiguities, checklist (see the schema Modes section); scenario-style exercises',
             'report': 'NO hands-on code; add claims, numbers, critique (see the schema Modes section)'}[mode]
    prompt = f"""Write the full study pack for one chapter.
- Chapter text: {bd / 'text' / (cid + '.md')} ({ch['words']} words; read all of it, in parts if long)
- Output: {bd / 'content' / (cid + '.json')}
- Schema: {R / 'references' / 'schema.md'} (read it, including the Modes section). MODE: {mode}.
- Document: {m['title']}, unit "{ch['title']}". {goal}
- Mode extras: {extra}.
- Pages: use the [p. N] markers{' (virtual pages)' if m.get('page_kind') == 'virtual' else ''}.
- Keep cloze cards to about one third; walkthrough 5-14 steps; counts scale down for short units.
When done run: python {ENG / 'validate.py'} {bd} --only {cid} --run-code  and fix until 0 errors (warnings are printed; fix the easy ones)."""
    (bd / 'next_prompt.txt').write_text(prompt, encoding='utf-8')
    print(prompt)

def site_index():
    cards = []
    for bd in sorted(BOOKS.iterdir()):
        if not (bd / 'manifest.json').exists(): continue
        m = json.loads((bd / 'manifest.json').read_text(encoding='utf-8'))
        if m.get('private') or not (DOCS / bd.name / 'index.html').exists(): continue
        done = sum(1 for l in progress_lines(bd.name) if 'status: done' in l)
        cards.append(f'<a class="b" href="{bd.name}/"><b>{m["title"]}</b><div class="m">{m.get("mode", "technical")} · {done}/{len(m["chapters"])} chapters ready</div></a><div class="m" style="margin:-6px 0 12px 16px"><a href="{bd.name}/quick-revision.html">quick revision sheet</a></div>')
    page = (DOCS / 'index.html').read_text(encoding='utf-8')
    page = re.sub(r'<!-- books -->.*?</main>', '<!-- books -->\n' + '\n'.join(cards) + '\n</main>', page, flags=re.S)
    (DOCS / 'index.html').write_text(page, encoding='utf-8')

def leak_check():
    names = []
    nf = R / '.private-names'
    if nf.exists(): names = [x.strip() for x in nf.read_text(encoding='utf-8').splitlines() if x.strip()]
    staged = subprocess.run(['git', 'diff', '--cached', '--name-only'], cwd=R, text=True, capture_output=True).stdout.split()
    private_books = [bd.name for bd in BOOKS.iterdir() if (bd / 'manifest.json').exists() and json.loads((bd / 'manifest.json').read_text(encoding='utf-8')).get('private')]
    bad = [f for f in staged if any(f.startswith(f'books/{b}/') or f.startswith(f'docs/{b}/') for b in private_books)]
    if names:
        rx = re.compile(r'\b(' + '|'.join(map(re.escape, names)) + r')\b', re.I)
        for f in staged:
            p = R / f
            if p.exists() and p.suffix in ('.json', '.html', '.md', '.py', '.txt') and rx.search(p.read_text(encoding='utf-8', errors='replace')):
                bad.append(f + ' (private name)')
    return bad

def cmd_finish(a):
    bd = BOOKS / a.slug; m = man(a.slug)
    run([PY, ENG / 'validate.py', bd, '--only', a.chid, '--run-code'])
    d = json.loads((bd / 'content' / f'{a.chid}.json').read_text(encoding='utf-8'))
    args = [PY, ENG / 'build.py', bd, '--name', m['title']]
    if not m.get('private'): args += ['--public', DOCS / a.slug]
    run(args)
    n = f"{len(d.get('walkthrough', []))} steps, {len(d.get('cards', []))} cards" + (f", {len(d['handson'])} hands-on" if d.get('handson') else '')
    p = bd / 'PROGRESS.md'
    txt = re.sub(rf'^({a.chid} \|.*)\| status: todo.*$', rf'\1| status: done {datetime.date.today()} ({n})', p.read_text(encoding='utf-8'), flags=re.M)
    p.write_text(txt, encoding='utf-8')
    if m.get('private'):
        print(f"Private document: built locally only -> {bd / 'site' / 'revision.html'} (not committed)"); return
    site_index()
    subprocess.run(['git', 'add', '-A'], cwd=R)
    bad = leak_check()
    if bad:
        subprocess.run(['git', 'reset', '-q'], cwd=R)
        sys.exit('NOT committed, private content staged: ' + ', '.join(bad))
    msg = f"{a.slug}: {a.chid} pack ({m['title'][:50]})\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
    if subprocess.run(['git', 'diff', '--cached', '--quiet'], cwd=R).returncode == 0:
        print('nothing to commit'); return
    run(['git', 'commit', '-q', '-m', msg])
    rc = run(['git', 'push', '-q', 'origin', 'main'], check=False)
    print('pushed' if rc == 0 else 'push failed: run  git push  yourself')
    print(f'Live in 1-2 min: https://gau2112.github.io/revision-saathi/{a.slug}/')

def cmd_rebuild(a):
    """Re-render every book with the current app template (after a UI change), then commit + push public output."""
    for bd in sorted(BOOKS.iterdir()):
        if not (bd / 'manifest.json').exists() or not any((bd / 'content').glob('ch*.json')): continue
        m = json.loads((bd / 'manifest.json').read_text(encoding='utf-8'))
        args = [PY, ENG / 'build.py', bd, '--name', m['title']]
        if not m.get('private'): args += ['--public', DOCS / bd.name]
        run(args)
    site_index()
    subprocess.run(['git', 'add', '-A'], cwd=R)
    bad = leak_check()
    if bad:
        subprocess.run(['git', 'reset', '-q'], cwd=R); sys.exit('NOT committed, private content staged: ' + ', '.join(bad))
    if subprocess.run(['git', 'diff', '--cached', '--quiet'], cwd=R).returncode == 0:
        print('nothing to commit'); return
    run(['git', 'commit', '-q', '-m', (a.message or 'Rebuild all books with the current app template') + '\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>'])
    rc = run(['git', 'push', '-q', 'origin', 'main'], check=False)
    print('pushed' if rc == 0 else 'push failed: run  git push  yourself')

def cmd_status(a):
    for bd in sorted(BOOKS.iterdir()):
        if not (bd / 'manifest.json').exists(): continue
        m = json.loads((bd / 'manifest.json').read_text(encoding='utf-8'))
        ls = [l for l in progress_lines(bd.name) if l.startswith('ch')]
        done = sum(1 for l in ls if 'status: done' in l)
        nxt = next((l.split(' | ')[0] + ' ' + l.split(' | ')[1][:50] for l in ls if 'status: todo' in l), '-')
        print(f"{bd.name:28} {m.get('mode', 'technical'):9} {'private' if m.get('private') else 'public':7} {done:>2}/{len(ls):<2}  next: {nxt}")

def main():
    try: sys.stdout.reconfigure(encoding='utf-8')
    except Exception: pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    n = sp.add_parser('new'); n.add_argument('file'); n.add_argument('--slug'); n.add_argument('--title')
    n.add_argument('--mode', choices=['technical', 'policy', 'report']); n.add_argument('--private', action='store_true')
    n.add_argument('--target-words', type=int, default=9000)
    x = sp.add_parser('next'); x.add_argument('slug')
    f = sp.add_parser('finish'); f.add_argument('slug'); f.add_argument('chid')
    sp.add_parser('status')
    rb = sp.add_parser('rebuild'); rb.add_argument('-m', '--message')
    a = ap.parse_args()
    {'new': cmd_new, 'next': cmd_next, 'finish': cmd_finish, 'status': cmd_status, 'rebuild': cmd_rebuild}[a.cmd](a)

if __name__ == '__main__':
    main()
