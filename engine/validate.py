"""validate.py: check every content/chNN.json study pack. No AI model.

Usage: python validate.py BOOKDIR [--only ch03]

Checks: valid JSON and required keys, counts in range, page numbers inside the chapter,
quiz answer index valid and positions varied, cloze syntax, answer lengths, and copying
(any run of 13+ words that also appears in the chapter text). Writes BOOKDIR/validate_report.md.
Exit 0 = no errors (warnings allowed), 1 = errors.
"""
import argparse, json, pathlib, re, sys
from collections import Counter

RANGES = {'walkthrough': (5, 14), 'terms': (8, 25), 'cards': (20, 45), 'exercises': (6, 10),
          'quiz': (8, 12), 'quick_revision': (12, 20)}
REQ = ['id', 'title', 'pages', 'big_idea', 'eli5', 'walkthrough', 'terms', 'cards', 'exercises', 'quiz', 'quick_revision']
N = 13

def words(t):
    return re.findall(r"[a-z0-9]+", t.lower())

def grams(ws, n=N):
    return {' '.join(ws[i:i + n]) for i in range(len(ws) - n + 1)}

def strings(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values(): yield from strings(v)
    elif isinstance(o, list):
        for v in o: yield from strings(v)

def check(path, man, textdir):
    err, warn = [], []
    try:
        d = json.loads(path.read_text(encoding='utf-8'))
    except Exception as e:
        return [f'not valid JSON: {e}'], []
    for k in REQ:
        if k not in d: err.append(f'missing key: {k}')
    mode = man.get('mode', 'technical')
    nwords = next((c['words'] for c in man['chapters'] if c['id'] == path.stem), 9000)
    scale = 0.5 if nwords < 4000 else 1.0
    for k, (lo, hi) in RANGES.items():
        n = len(d.get(k, []))
        lo_ = max(3, int(lo * scale))
        if n < lo_ or n > hi: warn.append(f'{k}: {n} items (expected {lo_}-{hi})')
    extra = {'policy': {'clauses': 5, 'risks': 3, 'ambiguities': 2, 'checklist': 5},
             'report': {'claims': 4, 'numbers': 3, 'critique': 3}}.get(mode, {})
    rich = {'scenarios': (3, 5), 'field_notes': (3, 5), 'qa': (15, 30)} if mode == 'technical' else {'scenarios': (2, 4), 'field_notes': (2, 4), 'qa': (12, 25)}
    for k, (lo, hi) in rich.items():
        n = len(d.get(k, []))
        lo_ = max(2, int(lo * scale))
        if n < lo_ or n > hi: warn.append(f'{k}: {n} items (expected {lo_}-{hi})')
    for i, s in enumerate(d.get('scenarios', [])):
        ap_ = s.get('approaches', [])
        if not s.get('situation') or not s.get('question') or not s.get('recommended'):
            err.append(f'scenarios[{i}]: needs situation, question and recommended')
        if len(ap_) < 2: err.append(f'scenarios[{i}]: needs at least 2 approaches')
        for j, x in enumerate(ap_):
            if not all(x.get(f) for f in ('name', 'how', 'pros', 'cons')): err.append(f'scenarios[{i}].approaches[{j}]: needs name, how, pros, cons')
    for i, x in enumerate(d.get('field_notes', [])):
        if not all(x.get(f) for f in ('title', 'what_happened', 'why', 'lesson')): err.append(f'field_notes[{i}]: needs title, what_happened, why, lesson')
    lv = Counter()
    for i, x in enumerate(d.get('qa', [])):
        if not x.get('q') or not x.get('a'): err.append(f'qa[{i}]: needs q and a')
        if x.get('level') not in ('basic', 'deeper', 'senior'): err.append(f'qa[{i}]: level must be basic, deeper or senior')
        lv[x.get('level')] += 1
    if d.get('qa') and len(lv) < 3: warn.append(f'qa levels not mixed: {dict(lv)}')
    for k, lo in extra.items():
        if len(d.get(k, [])) < max(2, int(lo * scale)): warn.append(f'{mode} mode: {k} has {len(d.get(k, []))} items (aim {lo}+)')
    ch = next((c for c in man['chapters'] if c['id'] == path.stem), None)
    lo, hi = (ch['pages'] if ch else (0, 10 ** 6))
    for k in ('walkthrough', 'tradeoffs', 'terms', 'cards', 'exercises', 'quiz', 'real_world', 'clauses', 'risks', 'ambiguities', 'claims', 'numbers', 'scenarios', 'field_notes', 'qa'):
        for i, it in enumerate(d.get(k, [])):
            p = it.get('page')
            if k in ('real_world', 'field_notes') and p is None:
                continue                                   # page optional for real-world examples
            if not isinstance(p, int) or not (lo <= p <= hi):
                err.append(f'{k}[{i}]: page {p!r} outside {lo}-{hi}')
    for i, c in enumerate(d.get('cards', [])):
        t = c.get('type')
        if t == 'cloze':
            if not re.search(r'\{\{c\d+::.+?\}\}', c.get('text', '')): err.append(f'cards[{i}]: cloze without {{{{c1::...}}}}')
        elif t == 'basic':
            if not c.get('front') or not c.get('back'): err.append(f'cards[{i}]: basic card needs front and back')
            elif len(c['back'].split()) > 45: warn.append(f'cards[{i}]: back has {len(c["back"].split())} words (aim ≤ 40)')
        else:
            err.append(f'cards[{i}]: type must be basic or cloze')
    fronts = Counter((c.get('front') or c.get('text', '')).strip().lower() for c in d.get('cards', []))
    for f, n in fronts.items():
        if n > 1: warn.append(f'duplicate card: {f[:60]}')
    pos = Counter()
    for i, q in enumerate(d.get('quiz', [])):
        opts, a = q.get('options', []), q.get('answer')
        if len(opts) < 3 or not isinstance(a, int) or not (0 <= a < len(opts)):
            err.append(f'quiz[{i}]: needs 3-5 options and a valid 0-based answer index')
        else:
            pos[a] += 1
    if d.get('quiz') and pos and max(pos.values()) > 0.6 * len(d['quiz']):
        warn.append(f'quiz answers mostly in one position: {dict(pos)}')
    if mode == 'technical' and sum(1 for e in d.get('exercises', []) if e.get('level') == 'design') < 2:
        warn.append('fewer than 2 design-level exercises')
    for i, s in enumerate(d.get('walkthrough', [])):
        n = len(s.get('explain', '').split())
        if n < 50 or n > 200: warn.append(f'walkthrough[{i}] explain has {n} words (aim 80-160)')
        dg = s.get('diagram') or ''
        if dg and (len(dg.split('\n')) > 14 or max(len(l) for l in dg.split('\n')) > 64):
            warn.append(f'walkthrough[{i}]: diagram larger than 12x60')
    # hands-on code: compiles, standard library only, nothing risky
    risky = re.compile(r'\b(socket|urllib|http\.client|requests|subprocess|ctypes|shutil\.rmtree|os\.remove|os\.unlink|os\.rmdir|os\.system|eval\(|exec\(|__import__)')
    for i, h in enumerate(d.get('handson', [])):
        code = h.get('code', '')
        try:
            compile(code, f'handson[{i}]', 'exec')
        except SyntaxError as e:
            err.append(f'handson[{i}]: does not compile: {e.msg} (line {e.lineno})'); continue
        for m in re.finditer(r'^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+(?:\s*,\s*[\w.]+)*))', code, re.M):
            mods = [m.group(1)] if m.group(1) else [x.strip() for x in m.group(2).split(',')]
            for mod in mods:
                if mod.split('.')[0] not in sys.stdlib_module_names:
                    err.append(f'handson[{i}]: imports {mod}, not in the standard library')
        if risky.search(code):
            err.append(f'handson[{i}]: uses {risky.search(code).group(1)}; not allowed in study code')
        if len(code.splitlines()) > 60:
            warn.append(f'handson[{i}]: {len(code.splitlines())} lines (aim ≤ 45)')
    if mode == 'technical' and not d.get('handson'): warn.append('no hands-on code')
    if not d.get('real_world'): warn.append('no real-world examples')
    for k_ in ('my_project', 'case_study'):
        if k_ in d: err.append(f'{k_} is retired: put these in real_world (dimension "Large government portal")')
    if mode == 'technical' and len({x.get('dimension') for x in d.get('real_world', [])}) < 4: warn.append('real_world covers fewer than 4 dimensions')
    # names that must never appear (one per line in the git-ignored file .private-names at the repo root)
    nf = pathlib.Path(__file__).resolve().parent.parent / '.private-names'
    names = [x.strip() for x in nf.read_text(encoding='utf-8').splitlines() if x.strip()] if nf.exists() else []
    banned = re.compile(r'\b(' + '|'.join(map(re.escape, names)) + r')\b', re.I) if names else re.compile(r'(?!x)x')
    for s_ in strings(d):
        if banned.search(s_): err.append(f'names a real project/organisation: {banned.search(s_).group(0)}'); break
    # copying check
    tf = textdir / f'{path.stem}.md'
    if tf.exists():
        src = grams(words(tf.read_text(encoding='utf-8')))
        hits = []
        for s in strings(d):
            ws = words(s)
            for g in grams(ws):
                if g in src:
                    hits.append(g); break
        if hits:
            warn.append(f'{len(hits)} field(s) copy 13+ words from the book, e.g. "{hits[0]}"')
    return err, warn

def run_code(path):
    import subprocess, tempfile
    d = json.loads(path.read_text(encoding='utf-8'))
    for i, h in enumerate(d.get('handson', [])):
        with tempfile.TemporaryDirectory() as td:
            f = pathlib.Path(td) / 'handson.py'; f.write_text(h['code'], encoding='utf-8')
            try:
                r = subprocess.run([sys.executable, '-I', str(f)], cwd=td, capture_output=True, text=True, timeout=15)
                ok = r.returncode == 0
                print(f"  handson[{i}] {'runs' if ok else 'FAILS'}: {h.get('title','')}" + ('' if ok else ' -> ' + r.stderr.strip().splitlines()[-1][:160]))
            except subprocess.TimeoutExpired:
                print(f'  handson[{i}] TIMEOUT (>15 s): {h.get("title","")}')

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('bookdir'); ap.add_argument('--only')
    ap.add_argument('--run-code', action='store_true', help='also run each hands-on program (after the static safety checks pass)')
    a = ap.parse_args()
    try: sys.stdout.reconfigure(encoding='utf-8')
    except Exception: pass
    bd = pathlib.Path(a.bookdir)
    man = json.loads((bd / 'manifest.json').read_text(encoding='utf-8'))
    files = sorted((bd / 'content').glob('ch*.json'))
    if a.only: files = [f for f in files if f.stem == a.only]
    if not files: sys.exit('No content/chNN.json files yet.')
    rep, total_err = ['# Validation report', ''], 0
    for f in files:
        e, w = check(f, man, bd / 'text')
        total_err += len(e)
        status = 'FAIL' if e else ('OK (warnings)' if w else 'OK')
        print(f'{f.stem}: {status}  errors {len(e)}  warnings {len(w)}')
        for x in e: print(f'  ERROR {x}')
        for x in w: print(f'  warn  {x}')
        if a.run_code and not e:
            run_code(f)
        rep += [f'## {f.stem}: {status}'] + [f'- ERROR {x}' for x in e] + [f'- warn {x}' for x in w] + ['']
    done = {f.stem for f in (bd / 'content').glob('ch*.json')}
    missing = [c['id'] for c in man['chapters'] if c['id'] not in done]
    if missing and not a.only:
        print('missing packs: ' + ', '.join(missing)); rep.append('Missing packs: ' + ', '.join(missing))
    (bd / 'validate_report.md').write_text('\n'.join(rep), encoding='utf-8')
    sys.exit(1 if total_err else 0)

if __name__ == '__main__':
    main()
