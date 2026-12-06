/* saathi-sync: keep study progress in one GitHub repo so every device sees the same progress.
   Simple by design (owner's choice, 7 Dec 2026): login gautam / gautam; progress is not secret.
   - config.json in the repo holds the write key, scrambled with the password (so GitHub does not cancel it).
   - Each deck's progress is progress/<key>.json in the repo. Loaded when the page opens, saved 3 s after a change.
   Use:  SaathiSync.start({key, get:()=>state, set:s=>{state=s;redraw()}, merge:(local,remote)=>merged, button:el})
         SaathiSync.push()   // call after every local save
*/
window.SaathiSync = (() => {
  const OWNER = 'gau2112', REPO = 'saathi-progress', USER = 'gautam';
  const API = `https://api.github.com/repos/${OWNER}/${REPO}/contents/`;
  const CFG = `https://raw.githubusercontent.com/${OWNER}/${REPO}/main/config.json`;
  const LS = 'saathi-sync:key';
  let o = null, sha = null, timer = null, busy = false, again = false;
  const tok = () => localStorage.getItem(LS);
  const b64e = s => btoa(unescape(encodeURIComponent(s)));
  const b64d = s => decodeURIComponent(escape(atob(s.replace(/\n/g, ''))));
  const unscramble = (enc, pw) => { const b = atob(enc); let t = ''; for (let i = 0; i < b.length; i++) t += String.fromCharCode(b.charCodeAt(i) ^ pw.charCodeAt(i % pw.length)); return t; };
  const path = () => 'progress/' + o.key.replace(/[^\w.-]+/g, '_') + '.json';
  const hdr = () => ({ Authorization: 'Bearer ' + tok(), Accept: 'application/vnd.github+json' });
  function mark(t, title) { if (o && o.button) { o.button.textContent = t; o.button.title = title || ''; } }

  async function pull() {
    const r = await fetch(API + path() + '?t=' + Date.now(), { headers: hdr(), cache: 'no-store' });
    if (r.status === 404) { sha = null; return null; }
    if (!r.ok) throw new Error('read ' + r.status);
    const j = await r.json(); sha = j.sha; return JSON.parse(b64d(j.content));
  }
  async function write() {
    if (!tok()) return;
    if (busy) { again = true; return; }
    busy = true; mark('Saving…');
    try {
      for (let n = 0; n < 3; n++) {
        const body = { message: 'progress ' + o.key, content: b64e(JSON.stringify(o.get())), ...(sha ? { sha } : {}) };
        const r = await fetch(API + path(), { method: 'PUT', headers: hdr(), body: JSON.stringify(body) });
        if (r.ok) { sha = (await r.json()).content.sha; mark('Synced ✓', 'Progress saved on GitHub ' + new Date().toLocaleTimeString()); break; }
        if (r.status === 409 || r.status === 422) {           // another device saved first: merge and retry
          const remote = await pull(); if (remote) o.set(o.merge(o.get(), remote)); continue;
        }
        throw new Error('save ' + r.status);
      }
    } catch (e) { mark('Sync ⚠', String(e)); }
    busy = false; if (again) { again = false; write(); }
  }
  function push() { if (!o || !tok()) return; clearTimeout(timer); timer = setTimeout(write, 3000); }

  async function load() {
    mark('Loading…');
    try { const remote = await pull(); if (remote) o.set(o.merge(o.get(), remote)); mark('Synced ✓'); push(); }
    catch (e) { mark('Sync ⚠', String(e)); }
  }
  function dialog() {
    const d = document.createElement('div');
    d.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,.45);display:flex;align-items:center;justify-content:center;z-index:99';
    d.innerHTML = `<form style="background:var(--card,#fff);color:var(--ink,#111);padding:20px 22px;border-radius:10px;width:min(320px,90vw);font:16px system-ui">
      <b style="font-size:18px">Sign in to sync progress</b>
      <p style="margin:6px 0 12px;font-size:14px;opacity:.75">Your progress is kept on GitHub and comes back on any device.</p>
      <input name="u" placeholder="User" autocomplete="username" style="width:100%;padding:9px;margin:4px 0;font-size:16px;box-sizing:border-box">
      <input name="p" type="password" placeholder="Password" autocomplete="current-password" style="width:100%;padding:9px;margin:4px 0;font-size:16px;box-sizing:border-box">
      <p class="m" style="color:#c0392b;font-size:14px;min-height:1.2em;margin:6px 0"></p>
      <div style="display:flex;gap:8px;justify-content:flex-end"><button type="button" class="x">Not now</button><button>Sign in</button></div></form>`;
    document.body.appendChild(d);
    const f = d.querySelector('form'), msg = d.querySelector('.m');
    d.querySelector('.x').onclick = () => d.remove();
    f.u.focus();
    f.onsubmit = async ev => {
      ev.preventDefault(); msg.textContent = '';
      if (f.u.value.trim().toLowerCase() !== USER) { msg.textContent = 'Wrong user or password.'; return; }
      try {
        const c = await (await fetch(CFG + '?t=' + Date.now(), { cache: 'no-store' })).json();
        const t = unscramble(c.key, f.p.value);
        const r = await fetch(`https://api.github.com/repos/${OWNER}/${REPO}`, { headers: { Authorization: 'Bearer ' + t } });
        if (!r.ok) { msg.textContent = 'Wrong user or password.'; return; }
        localStorage.setItem(LS, t); d.remove(); load();
      } catch (e) { msg.textContent = 'Could not reach GitHub. Check the internet.'; }
    };
  }
  function start(opts) {
    o = opts;
    if (o.button) o.button.onclick = () => tok() ? (confirm('Sign out of sync on this device?') && (localStorage.removeItem(LS), mark('Sign in'))) : dialog();
    if (tok()) load(); else mark('Sign in', 'Sign in to keep progress on every device');
  }
  return { start, push };
})();
