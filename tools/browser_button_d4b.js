/* The d4builds part of the browser button, kept readable here.
   tools/make_button.py joins it into browser_button.js (one line, for a bookmark).
   No // comments and every statement ends with ; so the lines can be joined.

   A d4builds.gg build page keeps the build it loaded, and the game data its own
   planner uses (skill trees, War Plan trees, skill and War Plan wording, uniques), in
   its React state. The button finds both there and copies only the build and the
   names it uses. Nothing is clicked and nothing is changed on the page.
   gear_d4builds.py turns it into a build. */
const GG_d4b = async (raw) => {
  const root = document.getElementById('___gatsby') || document.body;
  const key = Object.keys(root).find(k => k.startsWith('__reactContainer') || k.startsWith('__reactFiber'));
  if (!key) throw new Error('page not ready');
  let start = root[key];
  if (start && start.stateNode && start.stateNode.current) start = start.stateNode.current;
  let data = null, build = null;
  const look = v => {
    if (!v || typeof v !== 'object' || Array.isArray(v)) return;
    if (!data && Array.isArray(v.skillTreeWhispers) && Array.isArray(v.skills)) data = v;
    if (!build && Array.isArray(v.variants) && v.warplans !== undefined && v.gear && v.class) build = v;
  };
  const stack = [start];
  let seen = 0;
  while (stack.length && seen < 200000 && !(data && build)) {
    const f = stack.pop();
    seen++;
    if (!f) continue;
    let h = f.memoizedState, n = 0;
    while (h && typeof h === 'object' && 'next' in h && n < 400) {
      look(h.memoizedState);
      if (Array.isArray(h.memoizedState)) look(h.memoizedState[0]);
      h = h.next;
      n++;
    }
    if (f.memoizedProps && typeof f.memoizedProps === 'object') look(f.memoizedProps.build);
    if (f.sibling) stack.push(f.sibling);
    if (f.child) stack.push(f.child);
  }
  if (!build) throw new Error('no build');
  if (!data) throw new Error('no game data');
  const ptr = (build.season || 0) >= 16;
  const pick = k => (ptr ? data[k + 'PTR'] : data[k]) || data[k] || [];
  const plans = {'War Plan Tactics': 'skillTreeTactics', Whispers: 'skillTreeWhispers', 'Nightmare Dungeons': 'skillTreeDungeons', Helltides: 'skillTreeHelltides', Undercity: 'skillTreeUndercity', 'Boss Lairs': 'skillTreeBosses', 'Infernal Hordes': 'skillTreeHordes', Pits: 'skillTreePits', "Tyrael's Boons": 'skillTreeTyraelsBoons'};
  const node = n => [n.id, n.name || '', n.total_rank || 0, n.url || '', n.large ? 1 : 0, n.diamond ? 1 : 0, n.large_circle ? 1 : 0];
  const out = {warplans: {}, text: {}, tree: [], uniques: {}, mercenary: []};
  const wanted = new Set();
  Object.entries(plans).forEach(([k, v]) => {
    out.warplans[k] = pick(v).filter(n => n && n.type === 'skill').map(node);
    out.warplans[k].forEach(n => wanted.add(n[1]));
  });
  const ct = (pick('skillTree') || {})[build.class] || [];
  out.tree = ct.filter(n => n && n.type === 'skill').map(node);
  out.tree.forEach(n => { if (n[4]) wanted.add(n[1]); });
  pick('skills').forEach(s => {
    if (!s || !wanted.has(s.name) || out.text[s.name]) return;
    out.text[s.name] = [[].concat(s.description || []), [].concat(s.description_list || []), [].concat(s.value1 || [])];
  });
  const versions = [build].concat(build.variants || []);
  const gearNames = new Set();
  versions.forEach(v => Object.values(v.gear || {}).forEach(g => { if (g) gearNames.add(g); }));
  [].concat(pick('uniques'), data.uniques || []).forEach(u => {
    if (u && gearNames.has(u.name) && !out.uniques[u.name]) out.uniques[u.name] = [u.type || '', u.mythic ? 1 : 0];
  });
  try {
    const pd = performance.getEntriesByType('resource').map(e => e.name).find(u => /\/page-data\/builds\/.*page-data\.json/.test(u));
    if (pd) {
      const j = await (await fetch(pd, {cache: 'force-cache'})).json();
      const hired = new Set(versions.map(v => v.mercenary2).filter(Boolean));
      out.mercenary = (((j.result || {}).pageContext || {}).mercenarySkillTrees || []).filter(n => hired.has(n.mercenary)).map(n => [n.mercenary, n.id, n.name || '', n.section || 0]);
    }
  } catch (e) {}
  const keep = ['name', 'variantName', 'index', 'order', 'class', 'season', 'gear', 'gearTypes', 'newStats', 'greaterAffixes', 'temperingStats', 'skills', 'skillTree', 'levelingOrder', 'warplans', 'warplanLevelingOrder', 'notes', 'charms', 'seal', 'mercenary2', 'mercenarySkill2', 'reinforcement2', 'mercenaryOpportunity2', 'mercenarySkillTree2', 'lastUpdated'];
  const slim = v => { const o = {}; keep.forEach(k => { if (v[k] !== undefined) o[k] = v[k]; }); return o; };
  const b = slim(build);
  b.variants = (build.variants || []).map(slim);
  const result = {d4gear: 1, button: 6, site: 'd4builds', link: location.href, ptr: ptr, build: b, names: out};
  return raw ? result : JSON.stringify(result);
};
