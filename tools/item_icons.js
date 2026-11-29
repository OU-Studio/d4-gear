// Gheed's Gear item type icons: original line art, one per item type.
// Each entry is the inside of a 64x64 SVG. "m" is the metal fill, "g" the gem fill and "d" the dark detail.
// Loaded into app.js by the build (see ICONS there); kept in its own file so it is easy to edit.
var GG_ICONS = {
  helm:
    '<path class="m" d="M14 40 C14 20 22 9 32 9 C42 9 50 20 50 40 L50 52 L41 56 L41 44 L23 44 L23 56 L14 52 Z"/>' +
    '<path class="d" d="M24 32 L40 32 L40 37 L34 37 L34 50 L30 50 L30 37 L24 37 Z"/>' +
    '<path class="m" d="M32 9 L32 4 M28 6 L36 6" stroke-width="3"/>',
  chest:
    '<path class="m" d="M20 8 L27 12 Q32 16 37 12 L44 8 L56 16 L52 30 L46 28 L46 56 Q32 60 18 56 L18 28 L12 30 L8 16 Z"/>' +
    '<path class="d" d="M32 20 L32 54 M22 32 Q32 38 42 32 M22 42 Q32 48 42 42" fill="none" stroke-width="2"/>',
  gloves:
    '<path class="m" d="M20 58 L20 40 L14 30 Q12 26 16 25 L22 32 L22 14 Q22 10 26 10 Q28 10 28 14 L28 28 L29 9 Q30 6 33 7 Q35 8 35 11 L35 28 L36 12 Q37 9 40 10 Q42 11 42 14 L42 30 L43 18 Q44 15 47 16 Q49 17 48 21 L46 44 L44 58 Z"/>' +
    '<path class="d" d="M18 50 L46 50" stroke-width="3"/>',
  pants:
    '<path class="m" d="M16 8 L48 8 L50 18 L54 58 L38 58 L33 26 L31 26 L26 58 L10 58 L14 18 Z"/>' +
    '<path class="d" d="M15 14 L49 14" stroke-width="3"/><path class="d" d="M32 16 L32 24" fill="none" stroke-width="2"/>',
  boots:
    '<path class="m" d="M18 6 L34 6 L34 38 Q42 40 52 46 Q58 50 56 56 L56 58 L14 58 L14 48 L18 40 Z"/>' +
    '<path class="d" d="M17 14 L35 14 M17 22 L35 22" stroke-width="2.5"/><path class="d" d="M14 52 L56 52" stroke-width="2"/>',
  amulet:
    '<path class="m" fill="none" d="M14 6 Q18 30 28 36 M50 6 Q46 30 36 36" stroke-width="2.5" stroke-dasharray="3 2"/>' +
    '<circle class="m" cx="32" cy="45" r="13"/><circle class="d" cx="32" cy="45" r="8"/><circle class="g" cx="32" cy="45" r="5"/>',
  ring:
    '<ellipse class="m" cx="32" cy="38" rx="19" ry="17"/><ellipse class="d" cx="32" cy="40" rx="12" ry="10"/>' +
    '<path class="m" d="M22 22 L26 14 L38 14 L42 22 Z"/><path class="g" d="M25 14 L28 6 L36 6 L39 14 Z"/>',
  sword:
    '<path class="m" d="M30 4 L34 4 L35 40 L29 40 Z"/><path class="d" d="M32 6 L32 38" stroke-width="1.5"/>' +
    '<path class="m" d="M20 40 L44 40 L44 45 L20 45 Z"/><path class="d" d="M29.5 45 L34.5 45 L34.5 56 L29.5 56 Z"/>' +
    '<circle class="g" cx="32" cy="59" r="3.5"/>',
  dagger:
    '<path class="m" d="M32 6 Q37 20 35 38 L29 38 Q27 20 32 6 Z"/><path class="m" d="M22 38 L42 38 L40 43 L24 43 Z"/>' +
    '<path class="d" d="M29.5 43 L34.5 43 L34 54 L30 54 Z"/><circle class="g" cx="32" cy="57" r="3.5"/>',
  axe:
    '<path class="d" d="M29 8 L35 8 L35 60 L29 60 Z"/>' +
    '<path class="m" d="M35 10 Q54 8 58 22 Q54 34 35 32 Z"/><path class="m" d="M29 12 Q18 14 14 22 Q18 30 29 30 Z"/>',
  mace:
    '<path class="d" d="M29.5 28 L34.5 28 L34.5 60 L29.5 60 Z"/>' +
    '<path class="m" d="M32 4 L38 12 L46 10 L44 18 L52 22 L44 26 L46 34 L38 32 L32 38 L26 32 L18 34 L20 26 L12 22 L20 18 L18 10 L26 12 Z"/>' +
    '<circle class="g" cx="32" cy="21" r="4"/>',
  staff:
    '<path class="d" d="M30 18 L34 18 L35 60 L29 60 Z"/>' +
    '<path class="m" fill="none" d="M32 20 Q20 16 22 8 Q24 2 32 4 Q40 2 42 8 Q44 16 32 20" stroke-width="3.5"/>' +
    '<circle class="g" cx="32" cy="11" r="5"/>',
  polearm:
    '<path class="d" d="M30 20 L34 20 L34 62 L30 62 Z"/>' +
    '<path class="m" d="M32 2 L37 14 L44 12 L40 24 L24 24 L20 12 L27 14 Z"/>',
  scythe:
    '<path class="d" d="M38 6 L42 6 L30 62 L26 62 Z"/>' +
    '<path class="m" d="M40 8 Q18 4 6 22 Q20 14 38 18 Z"/>',
  bow:
    '<path class="m" fill="none" d="M20 4 Q48 32 20 60" stroke-width="6"/>' +
    '<path class="d" d="M20 4 L20 60" fill="none" stroke-width="1.2"/><path class="d" d="M30 28 L34 28 L34 36 L30 36 Z"/>',
  crossbow:
    '<path class="m" fill="none" d="M8 26 Q32 10 56 26" stroke-width="5"/>' +
    '<path class="d" d="M8 26 L32 34 L56 26" fill="none" stroke-width="1.2"/>' +
    '<path class="m" d="M29 14 L35 14 L35 52 L39 60 L25 60 L29 52 Z"/>',
  wand:
    '<path class="m" d="M14 54 L44 18 L48 22 L18 58 Z"/><path class="g" d="M48 8 L52 16 L60 18 L52 22 L48 30 L44 22 L36 18 L44 16 Z"/>',
  focus:
    '<path class="m" d="M22 44 L42 44 L46 58 L18 58 Z"/><circle class="g" cx="32" cy="28" r="15"/>' +
    '<path class="d" d="M24 24 Q28 18 34 18" fill="none" stroke-width="2.5"/>',
  totem:
    '<path class="m" d="M22 6 L42 6 L44 26 L40 30 L40 58 L24 58 L24 30 L20 26 Z"/>' +
    '<circle class="d" cx="27" cy="16" r="3"/><circle class="d" cx="37" cy="16" r="3"/><path class="d" d="M26 24 L38 24" stroke-width="2.5"/>' +
    '<path class="g" d="M28 36 L36 36 L32 46 Z"/>',
  shield:
    '<path class="m" d="M32 4 L54 12 Q54 44 32 60 Q10 44 10 12 Z"/>' +
    '<path class="d" d="M32 12 L46 17 Q46 40 32 51 Q18 40 18 17 Z"/><path class="g" d="M32 22 L38 32 L32 42 L26 32 Z"/>',
  item:
    '<path class="m" d="M32 4 L56 32 L32 60 L8 32 Z"/><path class="g" d="M32 16 L44 32 L32 48 L20 32 Z"/>'
}

// Picks the icon for an item from its type text ("Two-Handed Axe", "Chest Armor") or its slot.
function ggIcon(kind, slot) {
  var k = String(kind || '').toLowerCase()
  var words = [
    ['crossbow', 'crossbow'], ['bow', 'bow'], ['dagger', 'dagger'], ['sword', 'sword'], ['glaive', 'polearm'],
    ['polearm', 'polearm'], ['scythe', 'scythe'], ['axe', 'axe'], ['mace', 'mace'], ['flail', 'mace'],
    ['quarterstaff', 'staff'], ['staff', 'staff'], ['wand', 'wand'], ['focus', 'focus'], ['totem', 'totem'],
    ['shield', 'shield'], ['helm', 'helm'], ['chest', 'chest'], ['glove', 'gloves'], ['pants', 'pants'],
    ['boots', 'boots'], ['amulet', 'amulet'], ['ring', 'ring']
  ]
  for (var i = 0; i < words.length; i++) if (k.indexOf(words[i][0]) >= 0) return words[i][1]
  var bySlot = { helm: 'helm', chest: 'chest', gloves: 'gloves', pants: 'pants', boots: 'boots', amulet: 'amulet',
    ring: 'ring', weapon: 'sword', ranged: 'bow', offhand: 'focus' }
  return bySlot[slot] || 'item'
}
