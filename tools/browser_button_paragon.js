/* The paragon part of the browser button, kept readable here.
   tools/make_button.py joins it into browser_button.js (one line, for a bookmark).
   No // comments and every statement ends with ; so the lines can be joined.

   It reads the paragon boards Mobalytics draws on the page: every square
   (div[data-node-id]) with its stat and type from the icon file names and whether it
   is lit, and the tooltip of each rare, legendary and glyph square, found by sending
   it a hover and reading what appears. A dark screen with a progress bar covers the
   page meanwhile. Nothing is clicked and nothing is changed on the page. */
const GG_scan = async (wanted) => {
  const out = {squares: [], tips: {}, note: ''};
  if (typeof document.querySelectorAll !== 'function') return out;
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const shade = document.createElement('div');
  shade.style.cssText = 'position:fixed;inset:0;z-index:2147483646;background:rgba(10,9,8,.86);display:flex;align-items:center;justify-content:center;pointer-events:none;font:15px Segoe UI,sans-serif;color:#ece3d6';
  shade.innerHTML = '<div style="background:#1c1c1c;border:1px solid #3d3128;border-radius:6px;padding:22px 26px;width:340px;max-width:80vw;box-shadow:0 8px 40px #000"><div style="color:#d4ad66;font:20px Palatino Linotype,serif;margin-bottom:10px">Gheed’s Gear</div><div data-gg="text">Reading the build…</div><div style="height:6px;background:#2a211c;border-radius:3px;margin-top:14px;overflow:hidden"><div data-gg="bar" style="height:100%;width:0;background:#d4ad66;transition:width .15s"></div></div><div data-gg="small" style="color:#8c7f73;font-size:12px;margin-top:10px">Leave the page as it is for a few seconds.</div></div>';
  document.body.appendChild(shade);
  out.shade = shade;
  const say = (text, part) => {
    shade.querySelector('[data-gg="text"]').textContent = text;
    if (part !== undefined) shade.querySelector('[data-gg="bar"]').style.width = Math.round(part * 100) + '%';
  };
  if (!wanted) return out;
  const startX = scrollX, startY = scrollY;
  let found = document.querySelectorAll('[data-node-id]');
  if (!found.length) {
    say('Finding the paragon boards…', 0.02);
    const head = [...document.querySelectorAll('h1,h2,h3,h4,h5,span,div')].find(e => e.children.length < 3 && /^\s*Paragon( Board)?s?\s*$/i.test(e.textContent || ''));
    if (head) head.scrollIntoView({block: 'start'});
    else scrollTo(0, document.body.scrollHeight * 0.6);
    for (let i = 0; i < 40 && !found.length; i++) {
      await sleep(100);
      found = document.querySelectorAll('[data-node-id]');
    }
  }
  if (!found.length) {
    out.note = 'The paragon boards weren’t on the page, so only the paragon path was copied. Scroll down to the Paragon section and click the button again to add the boards.';
    scrollTo(startX, startY);
    return out;
  }
  const file = u => (u || '').split('/').pop().split('?')[0].replace(/\.(webp|png|jpg)$/, '');
  const look = el => {
    const sp = el.querySelector('span[style*="background-image"]') || el;
    const st = sp.getAttribute('style') || '';
    const u = [...st.matchAll(/url\((?:&quot;|["'])?([^"')&]+)/g)].map(m => m[1]);
    const op = (st.match(/--paragon-node-icon-opacity:\s*([\d.]+)/) || [])[1];
    return [el.getAttribute('data-node-id'), file(u[0]), file(u[1]), op === '1' ? 1 : 0];
  };
  out.squares = [...found].map(look);
  const special = [...found].filter(el => /^(rare|legendary)(-active)?$|^$/.test(look(el)[2]));
  const fire = (el, names) => {
    const r = el.getBoundingClientRect();
    const o = {bubbles: true, cancelable: true, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, view: window};
    names.forEach(n => {
      const E = /pointer/.test(n) && typeof PointerEvent === 'function' ? PointerEvent : MouseEvent;
      [el, el.firstElementChild].filter(Boolean).forEach(t => t.dispatchEvent(new E(n, o)));
    });
  };
  for (let i = 0; i < special.length; i++) {
    const el = special[i];
    say('Reading the paragon boards… ' + (i + 1) + ' / ' + special.length, (i + 1) / special.length);
    const added = [];
    const mo = new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(a => { if (a.nodeType === 1) added.push(a); })));
    mo.observe(document.body, {childList: true, subtree: true});
    el.scrollIntoView({block: 'center', inline: 'center'});
    await sleep(40);
    fire(el, ['pointerover', 'pointerenter', 'mouseover', 'mouseenter', 'pointermove', 'mousemove']);
    await sleep(220);
    mo.disconnect();
    const text = added.filter(a => !shade.contains(a)).map(a => a.innerText || '').filter(t => t.trim().length > 3).sort((a, b) => b.length - a.length)[0] || '';
    if (text) out.tips[el.getAttribute('data-node-id')] = text.trim();
    fire(el, ['pointerout', 'pointerleave', 'mouseout', 'mouseleave']);
    await sleep(30);
  }
  scrollTo(startX, startY);
  return out;
};
const GG_done = (shade, ok, note, retry) => {
  if (!shade) { alert(ok ? 'Gheed’s Gear: build copied. Now click "Paste from browser" in the app.' + (note ? '\n\n' + note : '') : 'Gheed’s Gear: could not copy. Try again.'); return; }
  const text = shade.querySelector('[data-gg="text"]');
  const small = shade.querySelector('[data-gg="small"]');
  shade.querySelector('[data-gg="bar"]').style.width = '100%';
  shade.style.pointerEvents = 'auto';
  shade.style.cursor = 'pointer';
  if (ok) {
    text.innerHTML = '<b style="color:#78c47c">Build copied.</b> Now click <b>Paste from browser</b> in the app.';
    small.textContent = note || 'Click anywhere to close.';
    shade.onclick = () => shade.remove();
    if (!note) setTimeout(() => shade.remove(), 4000);
    return;
  }
  text.textContent = 'Ready to copy.';
  small.textContent = '';
  const b = document.createElement('button');
  b.textContent = 'Click to copy build';
  b.style.cssText = 'margin-top:14px;padding:10px 18px;background:#d4ad66;color:#0d0a09;font:bold 15px Segoe UI,sans-serif;border:0;border-radius:4px;cursor:pointer';
  small.appendChild(b);
  shade.onclick = () => { b.remove(); GG_done(shade, retry(), note, retry); };
};
