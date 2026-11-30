/* The Maxroll part of the browser button, kept readable here.
   tools/make_button.py joins it into browser_button.js (one line, for a bookmark).
   No // comments and every statement ends with ; so the lines can be joined.

   On a maxroll.gg build guide (or a d4planner page) the page already holds the whole planner build it was
   sent (window.__remixContext). Its names come from the game data file Maxroll's own
   tools load for that page (assets-ng.maxroll.gg/d4-tools/game/data.ptr.json); only the
   names this build uses are copied. Nothing is clicked and nothing is changed on the
   page. gear_maxroll.py turns it into a build. */
const GG_mx = async (raw) => {
  const find = (o, n) => {
    if (!o || typeof o !== 'object' || n > 12) return null;
    if (o.plannerProfile && o.plannerProfile.data) return o.plannerProfile;
    if (o.profile && o.profile.data && o.profile.class) return o.profile;
    for (const k in o) { const f = find(o[k], n + 1); if (f) return f; }
    return null;
  };
  const prof = find(((window.__remixContext || {}).state || {}).loaderData, 0);
  if (!prof) throw new Error('no build');
  let data = prof.data;
  if (typeof data === 'string') data = JSON.parse(data);
  const seen = performance.getEntriesByType('resource').map(e => e.name).find(u => /\/d4-tools\/game\/data\.ptr\.json/.test(u));
  const r = await fetch(seen || 'https://assets-ng.maxroll.gg/d4-tools/game/data.ptr.json', {credentials: 'omit', cache: 'force-cache'});
  if (!r.ok) throw new Error('game data ' + r.status);
  const g = await r.json();
  const ui = g.uiStrings || {};
  const attrs = g.attributes || {}, descs = g.attributeDescriptions || {}, forms = g.attributeFormulas || {};
  const skills = g.skills || {}, rewards = g.skillTreeRewards || {};
  const skillById = {};
  Object.values(skills).forEach(s => { if (s && s.id != null) skillById[s.id] = s.name; });
  const byNid = {};
  Object.entries(g.affixes || {}).forEach(([k, a]) => { if (a && a.id != null) byNid[a.id] = k; });
  const param = (a, at) => {
    const t = a.paramType, p = at.param;
    if (p == null) return '';
    if (t === 0) return (ui.damageType || {})[p] || '';
    if (t === 7) return (ui.resourceType || {})[p] || '';
    if (t === 5) return skillById[p] || '';
    if (t === 2) return (ui.ccTarget || {})[p] || '';
    return '';
  };
  const text = at => {
    const a = attrs[at.id] || {};
    const d = descs[a.name];
    if (!d) return [a.name || '', ''];
    return [a.name, d.replace(/\{value1\}/g, param(a, at) || '{value1}')];
  };
  const number = f => { const x = parseFloat(((forms[f] || [])[0] || {}).formula); return isFinite(x) ? x : null; };
  const profiles = (data.profiles || []).map(p => ({name: p.name, level: p.level, items: p.items || {}, skillTree: p.skillTree || {}, skillBar: p.skillBar || [], paragon: p.paragon || {}, mercenary: p.mercenary || null, widgetNotes: p.widgetNotes || {}, technique: p.technique || '', hidden: p.hidden || null}));
  const used = new Set();
  profiles.forEach(p => Object.values(p.items).forEach(i => used.add(String(i))));
  const items = {};
  used.forEach(i => { if ((data.items || {})[i]) items[i] = data.items[i]; });
  const out = {items: {}, affixes: {}, aspects: {}, skills: {}, bar: {}, glyphs: {}, mercenaries: {}, merc: {}};
  Object.values(items).forEach(it => {
    const gi = (g.items || {})[it.id] || {};
    out.items[it.id] = [gi.name || '', gi.type || '', gi.magicType == null ? -1 : gi.magicType];
    [].concat(it.implicits || [], it.explicits || [], it.tempered || []).forEach(e => {
      const k = e && byNid[e.nid];
      if (!k || out.affixes[e.nid]) return;
      out.affixes[e.nid] = [k, (g.affixes[k].attributes || []).map(text)];
    });
    (it.aspects || []).forEach(e => {
      const k = e && byNid[e.nid];
      const a = k && g.affixes[k];
      if (a) out.aspects[e.nid] = [k, a.prefix ? a.prefix + ' Aspect' : 'Aspect ' + (a.suffix || '').trim()];
    });
  });
  const st = g.skillTrees || {};
  const tree = (st[prof.class] || st[prof.class + '_NEW'] || {}).nodes || [];
  tree.forEach(n => {
    const w = rewards[n.rewardId];
    if (!w) return;
    const s = skills[w.power] || {};
    const mod = w.mod != null ? ((s.mods || []).find(m => m.id === w.mod) || {}).name || '' : '';
    out.skills[n.id] = [w.type, s.name || '', mod, w.power, w.ranks || 1];
  });
  profiles.forEach(p => p.skillBar.forEach(b => { if (b) out.bar[b] = (skills[b] || {}).name || ''; }));
  const pboards = g.paragonBoards || {}, pnodes = g.paragonNodes || {}, glyphs = g.paragonGlyphs || {};
  const paragon = {boards: {}, nodes: {}, thresholds: {}};
  const keys = new Set();
  profiles.forEach(p => ((p.paragon || {}).steps || []).forEach(s => ((s.data || {}).boards || []).forEach(b => {
    if (!b || !pboards[b.id]) return;
    if (b.glyph && glyphs[b.glyph]) out.glyphs[b.glyph] = glyphs[b.glyph].name || b.glyph;
    if (paragon.boards[b.id]) return;
    const pb = pboards[b.id];
    const at = {};
    (pb.nodes || []).forEach((k, i) => { if (k) { at[i] = k; keys.add(k); } });
    paragon.boards[b.id] = [pb.name || b.id, pb.width || 21, at];
  })));
  keys.forEach(k => {
    const n = pnodes[k] || {};
    const stats = (n.attributes || []).map(at => [text(at)[1], number(at.formula)]);
    const desc = n.power ? (skills[n.power] || {}).desc || '' : '';
    paragon.nodes[k] = [n.name || '', n.rarity || 0, stats, n.thresholds || [], desc, n.socket ? 1 : 0, n.thresholdAttributes || []];
    (n.thresholds || []).forEach(t => {
      const th = (g.paragonThresholds || {})[t];
      const a = th && (th.attributes || [])[0];
      if (a) paragon.thresholds[t] = [text(a)[1], String(a.value), th.classFilter || []];
    });
  });
  profiles.forEach(p => {
    const m = p.mercenary;
    if (!m) return;
    [m.id, m.support].forEach(id => {
      const c = (g.mercenaries || {})[id];
      if (!c) return;
      out.mercenaries[id] = c.name || id;
      (((g.skillTrees || {})[c.tree] || {}).nodes || []).forEach(n => {
        const w = rewards[n.rewardId];
        if (w) out.merc[id + ':' + n.id] = (skills[w.power] || {}).name || '';
      });
    });
    (m.supportSkills || []).forEach(s => { if (s && skills[s]) out.merc[s] = skills[s].name || ''; });
  });
  const slim = {id: prof.id, name: prof.name, class: prof.class, date: prof.date, season: data.season, activeProfile: data.activeProfile, profiles: profiles, items: items, globalNotes: data.globalNotes || {}, noteLists: data.noteLists || {}};
  const result = {d4gear: 1, button: 5, site: 'maxroll', link: location.href, build: slim, names: out, paragon: paragon};
  return raw ? result : JSON.stringify(result);
};
