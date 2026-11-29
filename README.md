# Gheed's Gear (desktop app)

A Diablo 4 helper for Windows. Hover items and skills in game and it tells you what to keep,
craft or trash for your build, and what to put points into.

It only reads: the text the game speaks for its screen reader (through the D4ME text log) and
the screen. It never sends input to the game or touches its memory.

## Install

Download `GheedsGear-Setup-<version>.exe` from the
[latest release](https://github.com/OU-Studio/d4-gear/releases/latest) and run it. It walks you
through putting the screen reader file in your Diablo IV folder and the game settings to change.
The app checks for updates each time it opens.

Windows may warn that the installer is from an unknown publisher (it isn't code-signed yet):
choose **More info**, then **Run anyway**.

From the code instead: `run_live.bat` (installs what it needs the first time). F6 shows the build panel.

## Releasing a new version

1. Change `VERSION` in `version.py` and write what's new in `NOTES.md`.
2. Commit, then `git tag v<version>` and `git push --tags`.
3. GitHub builds the installer and publishes the release (`.github/workflows/build.yml`).
   Everyone's app offers the update the next time it opens.

- **Builds**: import a Mobalytics build with the browser button (F6 → Import build → Get the
  browser button), with all its versions (Starter, Midgame, Endgame…). Click a slot to edit it.
  The panel's Notes, Talisman and Mercenaries tabs show those parts of the guide.
- **Gear**: a tooltip follows the mouse with Equip / Craft / Keep / Trash and why. "★" lines
  mean it suits another version or saved build.
- **Levelling mode**: button on the panel; judges gear on main stat, ilvl and DPS/armour.
- **Gheed's Gear trading** (testers only, hidden until a tester code is typed in Setup): prices
  from the trade site on item tooltips; F8 on a hovered item lists it (button on the panel to
  paste your key from the website and pick region/season).
- **Skill tree**: hover a skill for how many points it needs; once each build node has been
  hovered, rings mark the whole tree (and the next point while levelling).

Saved builds and skill tree maps live in `Documents\Gheed's Gear` (it was `Documents\D4Gear` before 1.0.5 and moves across by itself). Settings are in `config.json`.

## Files

| | |
|---|---|
| `gear_live.py` | Starts the app: reads the log, runs the tooltip, panel and tree overlay |
| `gear_engine.py` | Scoring, crafting and verdicts (and levelling) |
| `gear_parser.py` | Turns the log text into items |
| `gear_icons.py` | Reads Greater Affix / enchant / temper icons from the screen |
| `gear_panel.py`, `gear_dialogs.py`, `gear_app.py` | The F6 panel and its editing windows |
| `gear_import.py`, `browser_button.js` | Mobalytics import |
| `gear_library.py` | Saved builds and versions |
| `gear_skills.py` | Skill tooltips and what to put points into |
| `gear_treemap.py` | Finds the skill tree on screen for the overlay |
| `gear_gheed.py` | Gheed's Gear price checks and listing |
| `gear_tutorial.py` | The first-run tutorial (its words are in `PAGES`) |
| `gear_update.py` | Checks GitHub for a newer release and installs it |
| `gear_paths.py`, `version.py` | Where files live; the version number |
| `installer/`, `build.ps1` | The Windows installer (Inno Setup) and a local build script |
| `screen-reader/` | Source of the screen reader file (SAAPI64.dll) and the script that signs and installs it |
| `gear_overlay.py` | Windows bits: see-through windows, hotkeys, mouse |

## Tests

    python -m unittest

Tests that need full-screen screenshots look in `test_shots/` and are skipped without them.
