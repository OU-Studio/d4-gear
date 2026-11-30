/* The InfinityBuilds part of the browser button, kept readable here.
   tools/make_button.py joins it into browser_button.js (one line, for a bookmark).
   No // comments and every statement ends with ; so the lines can be joined.

   On an infinitybuilds.gg build page it reads the build the page itself was sent
   (the page's own HTML, fetched again from the user's browser), and the names the
   page looks up itself from data.infinitybuilds.gg: affixes, items, skills, glyphs,
   charms and the paragon squares of the boards the build uses. Nothing is clicked and
   nothing is changed on the page. gear_infinity.py turns it into a build. */
const GG_ib = async (raw) => {
  const DATA = 'https://data.infinitybuilds.gg';
  const get = async (url, kind) => {
    const r = await fetch(url, {credentials: 'omit'});
    if (!r.ok) throw new Error(url.split('?')[0].split('/').pop() + ' ' + r.status);
    return kind === 'text' ? r.text() : r.json();
  };
  const tryGet = async url => { try { return await get(url); } catch (e) { return null; } };
  const html = await (await fetch(location.origin + location.pathname, {credentials: 'include', cache: 'no-store'})).text();
  const parts = [];
  const re = /self\.__next_f\.push\((\[[\s\S]*?\])\)<\/script>/g;
  let m;
  while ((m = re.exec(html))) { try { const x = JSON.parse(m[1]); if (typeof x[1] === 'string') parts.push(x[1]); } catch (e) {} }
  const s = parts.join('');
  const grab = start => {
    let d = 0, q = false, esc = false;
    for (let i = start; i < s.length; i++) {
      const c = s[i];
      if (q) { if (esc) esc = false; else if (c === '\\') esc = true; else if (c === '"') q = false; continue; }
      if (c === '"') q = true; else if (c === '{') d++; else if (c === '}' && --d === 0) return s.slice(start, i + 1);
    }
    return null;
  };
  const tail = location.pathname.replace(/\/+$/, '').split('/').pop();
  let build = null, at = -1;
  while ((at = s.indexOf('"build":{"id":"', at + 1)) >= 0) {
    try { const b = JSON.parse(grab(at + 8)); if (b && Array.isArray(b.variants) && (!build || (b.shareSlug && tail.endsWith(b.shareSlug)))) build = b; } catch (e) {}
  }
  if (!build) throw new Error('no build');
  const enc = new TextEncoder();
  const row = id => {
    const k = s.search(new RegExp('(^|\\n)' + id + ':'));
    if (k < 0) return undefined;
    let i = s.indexOf(id + ':', k) + id.length + 1;
    if (s[i] === 'T') {
      const comma = s.indexOf(',', i);
      const len = parseInt(s.slice(i + 1, comma), 16);
      let out = '', n = 0;
      i = comma + 1;
      while (n < len && i < s.length) { const c = String.fromCodePoint(s.codePointAt(i)); n += enc.encode(c).length; out += c; i += c.length; }
      return out;
    }
    const end = s.indexOf('\n', i);
    try { return JSON.parse(s.slice(i, end < 0 ? s.length : end)); } catch (e) { return undefined; }
  };
  const fix = (v, n) => {
    if (n > 40) return null;
    if (typeof v === 'string') {
      if (v === '$undefined') return null;
      if (/^\$[0-9a-f]+$/.test(v)) { const r = row(v.slice(1)); return r === undefined ? null : fix(r, n + 1); }
      if (/^\$L/.test(v)) return null;
      return v.startsWith('$$') ? v.slice(1) : v;
    }
    if (Array.isArray(v)) return v.map(x => fix(x, n + 1));
    if (v && typeof v === 'object') { const o = {}; for (const k in v) { if (k !== 'iconSprite' && k !== 'icon') o[k] = fix(v[k], n + 1); } return o; }
    return v;
  };
  build = fix(build, 0);
  const cls = build.classId || (build.snapshot || {}).classId || '';
  const norm = x => String(x || '').replace(/^(item|aspect)-\d+-/, '$1-');
  const items = new Set(), affixes = new Set(), aspects = new Set(), names = new Set();
  (build.variants || []).forEach(v => (v.gear || []).forEach(g => {
    if (!g) return;
    if (g.itemId) items.add(norm(g.itemId));
    if (g.aspectId) aspects.add(norm(g.aspectId));
    if (g.itemName) names.add(g.itemName);
    (g.affixes || []).forEach(a => a && a.affixId && affixes.add(a.affixId));
  }));
  (build.variants || []).forEach(v => { const t = v.talisman || {}; [].concat(t.sealAffixes || [], ...(t.charmAffixes || [])).forEach(a => a && typeof a === 'string' && affixes.add(a)); });
  const q = (k, set) => set.size ? '&' + k + '=' + encodeURIComponent([...set].join(',')) : '';
  const base = DATA + '/api/games/diablo4/';
  const gear = ((await get(base + 'build-data?classId=' + cls + '&mode=view&shape=2&locale=en&slim=1&gear=split' + q('itemIds', items) + q('affixIds', affixes) + q('aspectIds', aspects) + q('itemNames', names))).dataset || {}).gear || {};
  const klass = await get(base + 'class-data?classId=' + cls + '&locale=en');
  const tailData = await tryGet(base + 'class-data?classId=' + cls + '&locale=en&gear=tail');
  const out = {affixes: {}, items: {}, aspects: {}, skills: {}, glyphs: {}, charms: {}};
  (gear.affixes || []).forEach(a => { out.affixes[a.id] = a.label; });
  const seals = new Set((build.variants || []).map(v => (v.talisman || {}).seal).filter(Boolean));
  const tg = ((tailData || {}).dataset || {}).gear || {};
  (tg.affixes || []).forEach(a => { if (affixes.has(a.id) && !out.affixes[a.id]) out.affixes[a.id] = a.label; });
  [].concat(gear.items || [], (tg.items || []).filter(i => seals.has(i.id))).forEach(i => { out.items[i.id] = [i.label, i.rarity || '', i.slot || '']; });
  (gear.aspects || []).forEach(a => { out.aspects[a.id] = a.label || a.name; });
  const charms = new Set();
  (build.variants || []).forEach(v => ((v.talisman || {}).charms || []).forEach(c => c && charms.add(c)));
  (tg.charms || []).forEach(c => { if (charms.has(c.id)) out.charms[c.id] = c.name || c.label; });
  const tree = (((klass.skillTrees || {}).classes || {})[cls] || {}).nodes || [];
  tree.forEach(n => { out.skills[n.id] = [n.displayName, n.nodeKind, n.powerName, n.maxRanks]; });
  ((((klass.dataset || {}).paragon) || {}).glyphs || []).forEach(g => { out.glyphs[g.id] = g.label; });
  const paragon = {boards: {}, nodes: {}, stats: {}};
  const boards = new Set();
  (build.variants || []).forEach(v => { const p = v.paragon || {}; (p.activeNodes || []).concat(Object.keys(p.glyphs || {})).forEach(id => boards.add(String(id).split('::').slice(0, 2).join('::'))); (p.slots || []).forEach(x => x && x.boardId && boards.add(x.boardId)); });
  if (boards.size) {
    const ds = DATA + '/datasets/diablo4/en/';
    const nodes = ((await get(ds + 'paragon-nodes.' + cls + '.br')).paragon || {}).nodes || [];
    const stats = new Set();
    nodes.filter(n => boards.has(n.boardId)).forEach(n => {
      (n.statBonuses || []).forEach(b => stats.add(b.statId));
      if (n.threshold) stats.add(n.threshold.requiredStatId);
      paragon.nodes[n.id] = [(n.position || {}).x, (n.position || {}).y, n.nodeType, n.rarity, n.label, (n.statBonuses || []).map(b => [b.statId, b.value]), n.bonusStatIndices || [], n.threshold ? [n.threshold.requiredStatId, n.threshold.requiredValue, n.threshold.requiredValuePerBoard || 0, n.threshold.progressStatIds || []] : null, n.nodeType === 'legendary' ? n.description : ''];
    });
    const pc = await tryGet(ds + 'paragon-core-lite.br');
    (((pc || {}).paragon || {}).boards || []).forEach(b => { if (boards.has(b.id) || b.classId === cls) paragon.boards[b.id] = [b.slug, b.label, b.isEntryBoard ? 1 : 0]; });
    const core = await tryGet(ds + 'core-lite.br');
    const cp = (core || {}).paragon || {};
    stats.forEach(id => { const b = String(id).split(':')[0]; paragon.stats[id] = [(cp.statLabels || {})[id] || (cp.statLabels || {})[b] || '', (cp.statTemplates || {})[id] || (cp.statTemplates || {})[b] || '']; });
  }
  const keep = ['id', 'title', 'classId', 'shareSlug', 'description', 'season', 'activity', 'overview', 'strengths', 'weaknesses', 'howItPlays', 'howItWorks', 'mercenaryNotes', 'changelog', 'variants', 'authorName'];
  const slim = Object.fromEntries(keep.map(k => [k, build[k]]));
  slim.guides = ((build.snapshot || {}).meta || {}).variantGuides || {};
  const result = {d4gear: 1, button: 4, site: 'infinitybuilds', link: location.href, build: slim, names: out, paragon: paragon};
  return raw ? result : JSON.stringify(result);
};
