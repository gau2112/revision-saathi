"""build.py: build the offline revision app, a printable quick-revision sheet and an Anki deck
from whatever content/chNN.json packs exist. No AI model. Re-run after each new chapter.

Usage: python build.py BOOKDIR [--name "Short book name"]

Writes BOOKDIR/site/:
  revision.html        offline study app (phone + laptop): walkthrough, flashcards with spaced repetition,
                       exercises, quiz, terms, quick revision, interview questions; progress kept in the browser
  quick-revision.html  print-friendly A4 sheet (white, little ink): big idea + quick revision + terms per chapter
  anki.apkg            Anki deck (needs `pip install genanki`), else anki-basic.tsv and anki-cloze.tsv
"""
import argparse, hashlib, html, json, pathlib, re, sys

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
                 f"</ul><table>{terms}</table></section>")
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{e(name)}: quick revision</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><style>
@page{{size:A4;margin:14mm 13mm}} body{{font:9.6pt/1.45 "Segoe UI",Arial,sans-serif;color:#1b1b1a;background:#fff;max-width:820px;margin:0 auto;padding:12px}}
h1{{font-size:15pt;color:#1f3a5f;margin:0 0 6pt}} h2{{font-size:11.5pt;color:#1f3a5f;border-bottom:.6pt solid #ccc;padding-bottom:2pt;margin:12pt 0 5pt;break-after:avoid}}
h2 span{{font-weight:400;color:#888;font-size:8.5pt}} .big{{font-style:italic;margin:0 0 4pt}} ul{{margin:0 0 5pt 14pt;padding:0}} li{{margin:0 0 1.5pt}}
table{{border-collapse:collapse;width:100%;font-size:8.6pt}} td{{border-top:.5pt solid #e3e3e3;padding:2pt 4pt;vertical-align:top}} td:first-child{{width:24%;font-weight:600}}
section{{break-inside:auto}}</style></head><body><h1>{e(name)}: quick revision</h1>{body}</body></html>'''

APP = r'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">__ROBOTS__<title>__TITLE__</title><style>
:root{--bg:#fbfaf7;--card:#fff;--ink:#1d1d1b;--mut:#6b6b68;--line:#e4e2dc;--acc:#1f5fbf;--acc-t:#e8f0fc;--ok:#16825d;--ok-t:#e3f5ee;--bad:#b23a2e;--bad-t:#fbeae8;--warn:#b7791f}
@media (prefers-color-scheme:dark){:root{--bg:#161615;--card:#1f1f1e;--ink:#ecebe7;--mut:#a3a29d;--line:#33332f;--acc:#7fb0ff;--acc-t:#1d2a40;--ok:#4cc79a;--ok-t:#16302a;--bad:#ff8a7d;--bad-t:#3a1f1c;--warn:#e5b45c}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 "Segoe UI",system-ui,Arial,sans-serif}
header{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--line);padding:10px 16px;display:flex;gap:12px;align-items:center}
header a{color:var(--ink);text-decoration:none;font-weight:700}header .sp{flex:1}header .due{font-size:14px;color:var(--acc);font-weight:600}
main{max-width:760px;margin:0 auto;padding:16px}h1{font-size:24px;line-height:1.25;margin:4px 0 6px}h2{font-size:19px;margin:22px 0 8px}
.mut{color:var(--mut);font-size:14px}.box{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;margin:0 0 12px}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.ch{display:block;color:inherit;text-decoration:none}.ch.off{opacity:.45;pointer-events:none}
.bar{height:6px;background:var(--line);border-radius:3px;overflow:hidden;margin-top:8px}.bar i{display:block;height:100%;background:var(--acc)}
.tabs{display:flex;gap:6px;overflow-x:auto;margin:10px 0 14px;padding-bottom:4px}.tabs a{white-space:nowrap;padding:6px 12px;border:1px solid var(--line);border-radius:20px;color:var(--ink);text-decoration:none;font-size:14px}
.tabs a.on{background:var(--acc);border-color:var(--acc);color:#fff}
button{font:inherit;padding:9px 16px;border-radius:9px;border:1px solid var(--line);background:var(--card);color:var(--ink);cursor:pointer}
button.p{background:var(--acc);color:#fff;border-color:var(--acc)}button:disabled{opacity:.4}
pre{background:var(--acc-t);padding:10px;border-radius:8px;overflow-x:auto;max-width:100%;font-size:13px;line-height:1.35}.box{overflow-wrap:break-word;min-width:0}code{font-size:13px}
.tag{display:inline-block;font-size:12px;padding:1px 8px;border-radius:10px;background:var(--acc-t);color:var(--acc);margin-right:6px}
.pit{border-left:3px solid var(--warn);padding-left:10px}.rem{border-left:3px solid var(--ok);padding-left:10px;font-weight:600}
.flash{min-height:220px;display:flex;flex-direction:column;justify-content:center;text-align:center;font-size:19px}
.flash .back{margin-top:14px;padding-top:14px;border-top:1px dashed var(--line);font-size:17px}.cz{color:var(--acc);font-weight:700}
.grade{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:12px}.grade button{padding:10px 4px;font-size:14px}
.opt{display:block;width:100%;text-align:left;margin:6px 0}.opt.r{background:var(--ok-t);border-color:var(--ok)}.opt.w{background:var(--bad-t);border-color:var(--bad)}
table{border-collapse:collapse;width:100%;font-size:14px}td,th{border-top:1px solid var(--line);padding:6px;text-align:left;vertical-align:top}
details{margin:6px 0}summary{cursor:pointer;color:var(--acc)}input[type=search]{width:100%;font:inherit;padding:9px 12px;border-radius:9px;border:1px solid var(--line);background:var(--card);color:var(--ink)}
</style></head><body><header><a href="#/">__TITLE__</a><span class="sp"></span><a class="due" href="#/review" id="due"></a></header><main id="m"></main>
<script>
const BOOK=__DATA__;const KEY='rs:'+BOOK.slug;
let S;try{S=JSON.parse(localStorage.getItem(KEY))||{}}catch(e){S={}}S.c=S.c||{};S.q=S.q||{};S.w=S.w||{};S.x=S.x||{};S.r=S.r||{};S.i=S.i||{};
const save=()=>{try{localStorage.setItem(KEY,JSON.stringify(S))}catch(e){}};
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const today=()=>Math.floor(Date.now()/864e5);
const P=id=>BOOK.packs[id];const allCards=()=>Object.keys(BOOK.packs).flatMap(k=>P(k).cards.map(c=>({...c,ch:k})));
const isDue=c=>{const s=S.c[c.id];return !s||s.due<=today()};
const dueList=ch=>allCards().filter(c=>(!ch||c.ch===ch)&&isDue(c)).sort((a,b)=>(S.c[a.id]?0:1)-(S.c[b.id]?0:1));
function setDue(){const n=allCards().filter(c=>S.c[c.id]&&S.c[c.id].due<=today()).length,nw=allCards().filter(c=>!S.c[c.id]).length;
 document.getElementById('due').textContent=n?`Review ${n}`:(nw?`${nw} new cards`:'All caught up');}
function grade(c,g){const s=S.c[c.id]||{ivl:0,ease:2.5,n:0};
 if(g===0){s.ivl=0;s.ease=Math.max(1.3,s.ease-.2)}else{
 if(s.n===0)s.ivl=[0,1,1,4][g];else s.ivl=Math.max(1,Math.round(s.ivl*(g===1?1.2:g===2?s.ease:s.ease*1.3)));
 s.ease=Math.max(1.3,s.ease+(g===1?-.15:g===3?.15:0));s.n++}
 s.due=today()+s.ivl;S.c[c.id]=s;save();}
const front=c=>c.type==='cloze'?esc(c.text).replace(/\{\{c\d+::(.+?)(::.+?)?\}\}/g,'<span class="cz">[ … ]</span>'):esc(c.front);
const back=c=>c.type==='cloze'?esc(c.text).replace(/\{\{c\d+::(.+?)(::.+?)?\}\}/g,'<span class="cz">$1</span>')+(c.extra?`<div class="mut">${esc(c.extra)}</div>`:''):esc(c.back);
function stats(id){const p=P(id);if(!p)return 0;const w=(S.w[id]||0)/p.walkthrough.length,l=p.cards.filter(c=>S.c[c.id]&&S.c[c.id].n>0).length/p.cards.length,q=(S.q[id]||0);return Math.round((w+l+q)/3*100)}
function rec(id,k,v){S.r[id]=S.r[id]||{};S.r[id][k]=v;save()}
function recBox(id,k,ph){const v=(S.r[id]||{})[k]||'';return `<textarea rows="4" style="width:100%;font:inherit;padding:9px;border-radius:9px;border:1px solid var(--line);background:var(--card);color:var(--ink)" placeholder="${ph}" oninput="rec('${id}','${k}',this.value)">${esc(v)}</textarea>`}
function ivSave(id,k,f,v){S.i[id]=S.i[id]||{};S.i[id][k]=S.i[id][k]||{};S.i[id][k][f]=v;save()}
function ivScore(id,k,n){const t=document.querySelectorAll(`#iv${k} input[type=checkbox]`);let c=0;t.forEach(x=>{if(x.checked)c++});ivSave(id,k,'score',c+'/'+n);ivSave(id,k,'ticks',[...t].map(x=>x.checked));document.getElementById('ivs'+k).textContent=`Covered ${c} of ${n} key points`}
function home(){let h=`<h1>${esc(BOOK.title)}</h1><p class="mut">${Object.keys(BOOK.packs).length} of ${BOOK.chapters.length} chapters ready. Each chapter: walkthrough → cards → quiz. Review due cards daily (10 min).</p>
<div class="box row"><button class="p" onclick="location.hash='#/review'">Review cards</button><a href="#/search"><button>Search terms</button></a><span class="mut">Progress is saved in this browser.</span></div>`;
 let part='';for(const c of BOOK.chapters){if(c.part&&c.part!==part){part=c.part;h+=`<h2>${esc(part)}</h2>`}const p=P(c.id),pc=stats(c.id);
 h+=`<a class="ch box ${p?'':'off'}" href="#/ch/${c.id}/walk"><b>${esc(c.title)}</b><div class="mut">pp. ${c.pages[0]}–${c.pages[1]} · ${p?`${p.minutes||'~25'} min · ${p.cards.length} cards · ${pc}% done`:'not built yet'}</div>${p?`<div class="bar"><i style="width:${pc}%"></i></div>`:''}</a>`}
 return h}
const ALLTABS=[['walk','Walkthrough'],['cards','Cards'],['quiz','Quiz'],['hands','Hands-on','handson'],['clauses','Clauses','clauses'],['claims','Claims','claims'],['numbers','Numbers','numbers'],['risks','Risks','risks'],['amb','Open questions','ambiguities'],['check','Checklist','checklist'],['critique','Critique','critique'],['real','Real world','real_world'],['ex','Exercises'],['trade','Trade-offs','tradeoffs'],['terms','Terms'],['quick','Quick revision'],['iv','Interview','interview']];
const TABS_FOR=p=>ALLTABS.filter(t=>!t[2]||(p[t[2]]||[]).length);const PG=BOOK.page_kind==='virtual'?'loc.':'p.';
function chap(id,tab,arg){const p=P(id);if(!p)return home();const c=BOOK.chapters.find(x=>x.id===id);
 let h=`<div class="mut">${esc(c.part||'')}</div><h1>${esc(p.title||c.title)}</h1><div class="tabs">${TABS_FOR(p).map(([k,l])=>`<a class="${k===tab?'on':''}" href="#/ch/${id}/${k}">${l}</a>`).join('')}</div>`;
 if(tab==='walk'){const i=Math.min(+(arg??0),p.walkthrough.length);
  if(i===0)h+=`<div class="box"><p><b>Recall first (1 min).</b> <span class="mut">Before reading: what do you already know or expect here? 2-3 lines, rough is fine. Writing first makes the reading stick.</span></p>${recBox(id,'pre','e.g. replication = copies of data on several machines; leader takes writes…')}</div>`;
  if(i===0)h+=`<div class="box"><p><b>Big idea.</b> ${esc(p.big_idea)}</p><p><b>Why it matters.</b> ${esc(p.why_it_matters||'')}</p><p><b>In simple words.</b> ${esc(p.eli5)}</p></div>`;
  if(i<p.walkthrough.length){const s=p.walkthrough[i];S.w[id]=Math.max(S.w[id]||0,i+1);save();
   h+=`<div class="box"><div class="mut">Step ${i+1} of ${p.walkthrough.length} · ${esc(s.section||'')} · p. ${s.page}</div><h2>${esc(s.concept)}</h2><p>${esc(s.explain)}</p>${s.example?`<p><b>Example.</b> ${esc(s.example)}</p>`:''}${s.diagram?`<pre>${esc(s.diagram)}</pre>`:''}${s.pitfall?`<p class="pit"><b>Trap:</b> ${esc(s.pitfall)}</p>`:''}${s.remember?`<p class="rem">${esc(s.remember)}</p>`:''}</div>`;
   h+=`<div class="row">${i>0?`<a href="#/ch/${id}/walk/${i-1}"><button>← Back</button></a>`:''}<a href="#/ch/${id}/walk/${i+1}"><button class="p">${i+1<p.walkthrough.length?'Next →':'Finish'}</button></a></div>`}
  else h+=`<div class="box"><h2>Close the book: recall</h2><p class="mut">From memory, the 3-5 most important ideas of this chapter. Then compare.</p>${recBox(id,'post','1. … 2. … 3. …')}<details><summary>Compare with the quick revision</summary><ul>${p.quick_revision.slice(0,8).map(x=>`<li>${esc(x)}</li>`).join('')}</ul>${(S.r[id]||{}).pre?`<p class="mut"><b>What you wrote before reading:</b> ${esc(S.r[id].pre)}</p>`:''}</details></div><div class="box"><h2>Walkthrough done ✓</h2><p>Now lock it in: <a href="#/ch/${id}/cards">cards</a>, then the <a href="#/ch/${id}/quiz">quiz</a>.</p>${(p.connections||[]).length?'<p class="mut">Connections: '+p.connections.map(esc).join(' · ')+'</p>':''}</div>`}
 if(tab==='cards')return h+cardsView(dueList(id),id);
 if(tab==='quiz'){h+=`<div id="qz"></div>`;setTimeout(()=>quiz(id,0,0),0)}
 if(tab==='hands')h+=(p.handson||[]).map((x,i)=>`<div class="box"><h2>${esc(x.title)}</h2><div class="mut">${esc(x.concept||'')} · p. ${x.page}</div><p>${esc(x.goal||'')}</p><pre id="code${i}">${esc(x.code)}</pre><div class="row"><button onclick="navigator.clipboard&&navigator.clipboard.writeText(document.getElementById('code${i}').textContent).then(()=>this.textContent='Copied ✓')">Copy code</button><span class="mut">Save as handson.py, run: <code>${esc(x.run||'python handson.py')}</code></span></div><p><b>What you will see.</b> ${esc(x.expect||'')}</p>${x.try_next?`<p class="rem">Try next: ${esc(x.try_next)}</p>`:''}</div>`).join('')||'<p class="mut">None for this chapter yet.</p>';
 if(tab==='clauses')h+=(p.clauses||[]).map(x=>`<div class="box"><span class="tag">${esc(x.ref)}</span><span class="mut">${PG} ${x.page}</span><p><b>Says.</b> ${esc(x.says)}</p><p><b>Means.</b> ${esc(x.means)}</p>${x.watch_out?`<p class="pit"><b>Watch out:</b> ${esc(x.watch_out)}</p>`:''}</div>`).join('');
 if(tab==='risks')h+=`<div class="box"><table><tr><th>Risk</th><th>Impact</th><th>Mitigation</th></tr>${(p.risks||[]).map(x=>`<tr><td>${esc(x.risk)} <span class="mut">${PG} ${x.page}</span></td><td>${esc(x.impact)}</td><td>${esc(x.mitigation)}</td></tr>`).join('')}</table></div>`;
 if(tab==='amb')h+=(p.ambiguities||[]).map(x=>`<div class="box"><p><b>${esc(x.issue)}</b> <span class="mut">${PG} ${x.page}</span></p><p class="rem">Ask: ${esc(x.question)}</p></div>`).join('');
 if(tab==='check')h+=`<div class="box">${(p.checklist||[]).map(x=>`<label style="display:block;margin:6px 0"><input type="checkbox"> ${esc(x)}</label>`).join('')}</div>`;
 if(tab==='claims')h+=(p.claims||[]).map(x=>`<div class="box"><span class="tag">${esc(x.strength)}</span><span class="mut">${PG} ${x.page}</span><p><b>${esc(x.claim)}</b></p><p>${esc(x.evidence)}</p></div>`).join('');
 if(tab==='numbers')h+=`<div class="box"><table>${(p.numbers||[]).map(x=>`<tr><td><b>${esc(x.figure)}</b></td><td>${esc(x.meaning)} <span class="mut">${PG} ${x.page}</span></td></tr>`).join('')}</table></div>`;
 if(tab==='critique')h+=`<div class="box"><ul>${(p.critique||[]).map(x=>`<li>${esc(x)}</li>`).join('')}</ul></div>`;
 if(tab==='real')h+=(p.real_world||[]).map(x=>`<div class="box"><span class="tag">${esc(x.dimension||'Example')}</span><b>${esc(x.system)}</b><div class="mut">${esc(x.concept||'')}${x.page?' · p. '+x.page:''}</div><p>${esc(x.how)}</p>${x.lesson?`<p class="rem">${esc(x.lesson)}</p>`:''}</div>`).join('')||'<p class="mut">None for this chapter yet.</p>';
 if(tab==='ex')h+=p.exercises.map((e,i)=>`<div class="box"><span class="tag">${esc(e.level)}</span><span class="mut">p. ${e.page}</span><p><b>${i+1}.</b> ${esc(e.q)}</p>${e.hint?`<details><summary>Hint</summary><p>${esc(e.hint)}</p></details>`:''}<details><summary>Model answer</summary><p>${esc(e.answer)}</p></details></div>`).join('');
 if(tab==='trade')h+=(p.tradeoffs||[]).map(t=>`<div class="box"><h2>${esc(t.topic)} <span class="mut">p. ${t.page}</span></h2><table><tr><th></th><th>Good</th><th>Bad</th><th>Use when</th></tr>${t.options.map(o=>`<tr><td><b>${esc(o.name)}</b></td><td>${esc(o.good)}</td><td>${esc(o.bad)}</td><td>${esc(o.use_when)}</td></tr>`).join('')}</table></div>`).join('')||'<p class="mut">None for this chapter.</p>';
 if(tab==='terms')h+=`<div class="box"><table>${p.terms.map(t=>`<tr><td><b>${esc(t.term)}</b></td><td>${esc(t.meaning)} <span class="mut">p. ${t.page}</span></td></tr>`).join('')}</table></div>`;
 if(tab==='quick')h+=`<div class="box"><p><i>${esc(p.big_idea)}</i></p><ul>${p.quick_revision.map(x=>`<li>${esc(x)}</li>`).join('')}</ul></div>`;
 if(tab==='iv')h+=`<p class="mut">Answer out loud or in writing first, then open the key points and tick what you covered. For a live grilling, ask Claude: "interview me on ${id}".</p>`+((p.interview||[]).map((q,k)=>{const st=(S.i[id]||{})[k]||{},n=(q.points||[]).length;return `<div class="box" id="iv${k}"><p><b>${esc(q.q)}</b></p><textarea rows="4" style="width:100%;font:inherit;padding:9px;border-radius:9px;border:1px solid var(--line);background:var(--card);color:var(--ink)" placeholder="Your answer…" oninput="ivSave('${id}',${k},'ans',this.value)">${esc(st.ans||'')}</textarea><details><summary>Key points (${n})</summary>${(q.points||[]).map((x,j)=>`<label style="display:block;margin:6px 0"><input type="checkbox" ${(st.ticks||[])[j]?'checked':''} onchange="ivScore('${id}',${k},${n})"> ${esc(x)}</label>`).join('')}</details><div class="mut" id="ivs${k}">${st.score?'Covered '+st.score.replace('/',' of ')+' key points':''}</div></div>`}).join('')||'<p class="mut">None for this chapter.</p>');
 return h}
let Q=[];function cardsView(list,ch){Q=list;window._ch=ch;return `<div id="fc"></div>`+(setTimeout(()=>showCard(false),0),'')}
function showCard(open){const el=document.getElementById('fc');if(!el)return;setDue();
 if(!Q.length){el.innerHTML=`<div class="box"><h2>Nothing due ✓</h2><p class="mut">Come back tomorrow, or take the quiz.</p></div>`;return}
 const c=Q[0],st=S.c[c.id];el.innerHTML=`<div class="mut">${Q.length} to go · ${st?'review':'new'} · ${c.ch.toUpperCase()} p. ${c.page}${c.tag?' · '+esc(c.tag):''}</div><div class="box flash"><div>${front(c)}</div>${open?`<div class="back">${back(c)}</div>`:''}</div>`+
 (open?`<div class="grade"><button onclick="g(0)">Again</button><button onclick="g(1)">Hard</button><button class="p" onclick="g(2)">Good</button><button onclick="g(3)">Easy</button></div>`:`<button class="p" style="width:100%" onclick="showCard(true)">Show answer</button>`)}
function g(n){const c=Q.shift();grade(c,n);if(n===0)Q.splice(Math.min(3,Q.length),0,c);showCard(false)}
function quiz(id,i,score){const p=P(id),el=document.getElementById('qz');if(!el)return;
 if(i>=p.quiz.length){const pc=score/p.quiz.length;S.q[id]=Math.max(S.q[id]||0,pc);save();el.innerHTML=`<div class="box"><h2>Score ${score}/${p.quiz.length}</h2><p class="mut">Best: ${Math.round(S.q[id]*100)}%</p><button class="p" onclick="quiz('${id}',0,0)">Try again</button></div>`;return}
 const q=p.quiz[i];el.innerHTML=`<div class="mut">Question ${i+1} of ${p.quiz.length} · p. ${q.page}</div><div class="box"><p><b>${esc(q.q)}</b></p>${q.options.map((o,k)=>`<button class="opt" data-k="${k}">${esc(o)}</button>`).join('')}<div id="why"></div></div>`;
 el.querySelectorAll('.opt').forEach(b=>b.onclick=()=>{const k=+b.dataset.k,ok=k===q.answer;el.querySelectorAll('.opt').forEach(x=>{x.disabled=true;if(+x.dataset.k===q.answer)x.classList.add('r')});if(!ok)b.classList.add('w');
  document.getElementById('why').innerHTML=`<p>${ok?'✓ Right.':'✗ Not quite.'} ${esc(q.why)}</p><button class="p">Next</button>`;document.querySelector('#why button').onclick=()=>quiz(id,i+1,score+(ok?1:0))})}
function search(){setTimeout(()=>{const i=document.getElementById('s');i.focus();i.oninput=()=>{const t=i.value.toLowerCase().trim();const r=[];if(t.length>1)for(const k in BOOK.packs){for(const x of P(k).terms)if((x.term+' '+x.meaning).toLowerCase().includes(t))r.push(`<tr><td><b>${esc(x.term)}</b><div class="mut">${k.toUpperCase()} p. ${x.page}</div></td><td>${esc(x.meaning)}</td></tr>`);
 for(const s of P(k).walkthrough)if((s.concept+' '+s.explain).toLowerCase().includes(t))r.push(`<tr><td><a href="#/ch/${k}/walk/${P(k).walkthrough.indexOf(s)}">${esc(s.concept)}</a><div class="mut">${k.toUpperCase()} p. ${s.page}</div></td><td>${esc(s.remember||'')}</td></tr>`)}
 document.getElementById('sr').innerHTML=r.join('')||'<tr><td class="mut">No match.</td></tr>'}},0);
 return `<h1>Search</h1><input id="s" type="search" placeholder="e.g. quorum, LSM, idempotence"><table id="sr"></table>`}
function route(){const a=location.hash.replace(/^#\/?/,'').split('/');const m=document.getElementById('m');
 if(a[0]==='ch')m.innerHTML=chap(a[1],a[2]||'walk',a[3]);else if(a[0]==='review')m.innerHTML='<h1>Review</h1>'+cardsView(dueList(null),null);else if(a[0]==='search')m.innerHTML=search();else m.innerHTML=home();
 setDue();window.scrollTo(0,0)}
addEventListener('hashchange',route);route();
</script></body></html>'''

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
        print(f'Public copy (no my_project): {pd / "index.html"}')
    (out / 'quick-revision.html').write_text(quick_sheet(name, man, packs), encoding='utf-8')
    deck = anki(bd, name, packs, out)
    n = sum(len(p.get('cards', [])) for p in packs.values())
    print(f"{len(packs)}/{len(man['chapters'])} chapters, {n} cards")
    print(f"App:   {out / 'revision.html'}\nSheet: {out / 'quick-revision.html'}\nAnki:  {out / deck}")

if __name__ == '__main__':
    main()
