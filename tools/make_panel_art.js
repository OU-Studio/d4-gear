// Draws the build panel's pictures into assets\ (run after changing item_icons.js or gheed.svg):
//   node tools/make_panel_art.js
// Needs Node and Playwright (npm i playwright; npx playwright install chromium).
// slot-icons.png: one 96px cell per item type (columns, in ICONS order) and per rarity
// (rows, in RARITIES order), as gear_panel.py expects. gheed.png: the figure, twice size.
// item_icons.js is a copy of the website's site/icons.js (gheeds-gear repo): keep them alike.
const fs = require('fs')
const path = require('path')
const { chromium } = require('playwright')

const here = __dirname
const assets = path.join(here, '..', 'assets')
const ICONS = ['helm', 'chest', 'gloves', 'pants', 'boots', 'amulet', 'ring', 'sword', 'dagger', 'axe',
  'mace', 'staff', 'polearm', 'scythe', 'bow', 'crossbow', 'wand', 'focus', 'totem', 'shield', 'item']
// The website's rarity colours (site/app.css); "none" is a slot the build leaves empty.
const RARITIES = [['none', '#6f655c'], ['common', '#d9d9d9'], ['magic', '#7c7cff'], ['rare', '#f2e15b'],
  ['legendary', '#ef7d3a'], ['unique', '#c8a96a'], ['mythic', '#b48ae8']]
const CELL = 96

const GG_ICONS = new Function(fs.readFileSync(path.join(here, 'item_icons.js'), 'utf8') + '; return GG_ICONS')()
const METAL = '<defs><linearGradient id="gg-metal" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f1e2bb"/>' +
  '<stop offset=".5" stop-color="#b8935a"/><stop offset="1" stop-color="#5e4424"/></linearGradient></defs>'
const CSS = `body{margin:0;background:transparent}
.row{display:flex}.cell{width:${CELL}px;height:${CELL}px;display:flex;align-items:center;justify-content:center}
svg{width:70px;height:70px;filter:drop-shadow(0 2px 3px #000) drop-shadow(0 0 8px color-mix(in srgb,var(--rc) 55%,transparent))}
.none svg{filter:grayscale(1) brightness(.55) drop-shadow(0 2px 3px #000)}
.m{fill:url(#gg-metal);stroke:#120c06;stroke-width:1.5;stroke-linejoin:round}.m[fill=none]{fill:none;stroke:url(#gg-metal)}
.d{fill:#2a1f16;stroke:#7a5c34;stroke-width:1}.d[fill=none]{stroke:#2a1f16}
.g{fill:color-mix(in srgb,var(--rc) 80%,#fff);stroke:#000;stroke-width:1}`

;(async () => {
  const browser = await chromium.launch()
  const page = await browser.newPage({ deviceScaleFactor: 1 })
  const rows = RARITIES.map(([name, colour]) => `<div class="row ${name}" style="--rc:${colour}">` +
    ICONS.map(i => `<div class="cell"><svg viewBox="0 0 64 64">${METAL}${GG_ICONS[i]}</svg></div>`).join('') + '</div>')
  await page.setViewportSize({ width: CELL * ICONS.length, height: CELL * RARITIES.length })
  await page.setContent(`<style>${CSS}</style>${rows.join('')}`)
  await page.screenshot({ path: path.join(assets, 'slot-icons.png'), omitBackground: true })
  const svg = fs.readFileSync(path.join(here, 'gheed.svg'), 'utf8').replace('<svg ', '<svg width="480" height="680" ')
  await page.setViewportSize({ width: 480, height: 680 })
  await page.setContent(`<style>body{margin:0;background:transparent}</style>${svg}`)
  await page.screenshot({ path: path.join(assets, 'gheed.png'), omitBackground: true })
  await browser.close()
  console.log('Wrote assets/slot-icons.png and assets/gheed.png')
})()
