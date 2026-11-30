"""What kind of pick each skill tree node is. Mobalytics only says "talent" for all of them.

From Lord of Hatred on, each active skill has up to 15 ranks, then:
  - free modifiers (no skill point; Druid only): Human, Versatile, Werewolf, Werebear
  - one Major Upgrade, picked from three (the skill's capstone)
  - two Minor Upgrades, one from each pair
Names only, taken from the class skill lists Joe pointed to (Fextralife wiki, 2026-11-30).
A name missing here just shows as an upgrade without the Major label.
"""
import re

FREE = {"human", "versatile", "werewolf", "werebear"}

MAJOR_TEXT = """
# Druid
Maul: Wide Sweeps | Reckless Rage | Stone Fists
Claw: Viper Strikes | Lightning Claw | Dash
Storm Strike: Chain Reaction | Storm Hammer | Focused Strike
Wind Shear: Boomerang | Wind Swept | Solar Wind
Earth Spike: Megalith Stone | Seismic Shift | Aftershock
Landslide: Continental Shift | Vengeance of Earth | Land Mine
Stone Burst: Epicenter | Rumbling Stones | Living Stones
Shred: Storm Shred | Roundhouse | Critical Shred
Pulverize: Greater Pulverize | Shockwave | Mega Bear Punch
Tornado: Swelling Storm | Explosive Tornado | Greater Tornado
Lightning Storm: Supercell | Omnibolt | Hero of the Storm
Cyclone Armor: Greater Cyclone Armor | Slipstream | Reversal
Earthen Bulwark: Reconstruction | Earthen Shrapnel | Travertine Bulwark
Blood Howl: Hungering Howl | Spirit Howl | Berserking Howl
Debilitating Roar: Booming Roar | Survival Instincts | Roar of Resolve
Ravens: Raven Flock | Stormcrow | Migration
Poison Creeper: Germinate | Carnivorous | Toxic Vegetation
Wolves: Thrill of the Hunt | Werewolf Pack | Berserking
Hurricane: Rapid Intensification | Twin Storms | Derecho
Rabies: Malaise | Superinfection | Relapse
Trample: Brunt Force | Trampled Earth | Exsanguination
Boulder: Crushing Impact | Dolmen's Will | Landslip
Petrify: Greater Petrify | Seismic Shift | Enduring Consequences
Grizzly Rage: Immunity | Cornered Beast | Avatar of Nature
Lacerate: Hunter Killer | Toxin Outburst | Temperance Training
Cataclysm: Severe Storm | Terrible Twisters | Tectonic Spikes
# Paladin
Brandish: Cross Strike | Sword of Mastery | Returning Light
Holy Bolt: Ricocheting Bolt | Divine Bolt | Storm Bolt
Clash: Seize Them | Skirmish | Punishment
Advance: Flash of the Blade | Wave Dash | Vanguard's Rush
Blessed Shield: Shield of Justice | Shield of the Revenant | Shield of Retribution
Blessed Hammer: Shattering Blow | Disciple's Halo | Mortar Combat
Zeal: Zealot's Legacy | Death or Glory | Cull the Wicked
Shield Bash: Lay Siege | Smite | Breach
Divine Lance: Tip of the Spear | Zealous Joust | Divine Javelin
Fanaticism Aura: Rite of Vengeance | Rite of Humility | Rite of Redemption
Defiance Aura: Rite of Might | Rite of Prayer | Rite of Thorns
Holy Light Aura: Rite of Judgement | Rite of Mercy | Rite of Submission
Rally: Words of Rejuvenation | Words of Inspiration | Words of Sacrifice
Falling Star: Starfall | Fanatic Descent | Faster Than Light
Aegis: Stay Resolute | Faith Is My Shield | Impunity
Shield Charge: Relentless Charge | Virtuous Charge | Phalanx Charge
Purify: Sentence | Surrender | Absolution
Consecration: Hallowed Ground | Bastion | Sanctify
Spear of the Heavens: Pronouncement of Heaven | Part the Heavens | Fist of the Heavens
Condemn: Gather the Guilty | Atonement | Shepherd the Flock
Arbiter of Justice: Seraph's Wings | Reach of the Law | Divine Intervention
Zenith: Empyrean Edge | Sermon of Steel | Sunder
Fortress: Entrench | Barricade | Rampart of Thorns
Heaven's Fury: Triplicate | Walk With The Light | Final Justice
# Barbarian
Lunging Strike: Skewer | Impaling | Whirling
Bash: Heavy Knuckles | Violent Swings | Atomic Blast
Frenzy: Barrage | Throwing | Raging
Flay: Anemia | Hemorrhaging | The Flayer
Hammer of the Ancients: Explosive | Fissure | Ancestral
Whirlwind: Tornado | Bursting | Winding
Rend: Flailing | Blood Sworn | Scorching
Double Swing: Flurry | Twister | Slice and Dice
Upheaval: Trailblazing | Iron Burst | Suppress
Ground Stomp: Stomping Grounds | Seismic | Breach
Rallying Cry: Booming | Madawc | The World
Iron Skin: Juggernaut | Endure | Retaliation
Challenging Shout: Bawl | Talic | Raging
Kick: Power | Crimson | Madness
Leap: Death From Above | Earthshatter | Mosh
Charge: Merciless Assault | Phalanx | Battering Ram
War Cry: Mighty Roar | Korlic | The Scream
Mighty Throw: Spares | Rapid | Mightiest
Rupture: Gore | Blood Pool | All For One
Steel Grasp: Chain Whip | Devil's Chain | Solo Chain
Death Blow: Consecutive | Sonic Boom | Blast
Wrath of the Berserker: Maximum Carnage | Deep Impact | Full Throttle
Iron Maelstrom: Armageddon | Hidden Technique | Mastered Weapon
Call of the Ancients: Empowered | The Chosen | Highlander
# Sorceress
Arc Lash: Full Lash | Inescapable Reach | Icy Thrash
Fire Bolt: Twin Flame | Firefly | Shiver
Frost Bolt: Relentless Bolt | Shatter | Static Shock
Spark: Overcharged | Electric Blast | Firework
Chain Lightning: Chain Whipping | Power Flux | Chain of Cold
Charged Bolts: Surging Charge | Overload | Burn Through
Fireball: Instantaneous Destruction | Illumination | Frostball
Frozen Orb: Seeking Orb | Shattered Path | Great Orb of Fire
Ice Shards: Piercing Cold | Glacial Spike | Thunderbolt
Incinerate: Focused Flame | Flamethrower | Disintegration
Flame Shield: Scorch | Firebird | Flash
Frost Nova: Shatter | Cold Front | Freezing Mist
Ice Armor: Permafrost | Razor Ice | Blast Chill
Teleport: Electrobolt | Wormhole | Blaze
Hydra: Bathed in Flame | Behemoth | Frigid Hydra
Ice Blades: Ice Crack | Frozen Tomb | Blazing Blades
Lightning Spear: Chain Reaction | Flame Spear | Reverse Polarity
Familiar: Healing Flames | Fast As Lightning | Freezing Familiar
Ball Lightning: Attraction | Orbital | Implosion
Blizzard: Exposure | Hailstorm | Static Field
Firewall: Wildfire | Ring of Fire | Grounding
Meteor: Shooting Star | Air Burst | Comet
Unstable Currents: Ramping Currents | Boundless | Thunder God
Inferno: Lifecoil | Meteor Shower | Living Bomb
Deep Freeze: Frigid Ward | Bonechill | Glacier
# Rogue
Forceful Arrow: Pin | Ender | Cloudburst
Heartseeker: Procession | Devouring Arrow | Confluence
Blade Shift: Grenade Shift | Range of Motion | Impossible Escape
Puncture: Propulsion | Three of a Kind | Blight Burst
Invigorating Strike: Accumulating Strike | Quick Strike | Enervating Strike
Flurry: Encircling Blades | Transporter | Vehemence
Twisting Blades: Bladedancer | Sleight of Hand | Twisted Twin
Dance of Knives: Grenade Jumper | Star Shards | Fan of Knives
Penetrating Shot: Ballista | Shadow Shot | Trick Shot
Rapid Fire: Ruckus | Explosive Shot | Breakneck Quiver
Barrage: Multishot | Succession | Broadside
Shadow Step: Sight Unseen | Safe Arrival | Artifice
Caltrops: Catch Cold | Mired Sharpshooter | Pernicious Poisons
Dash: Echo | Detonation | Primer
Dark Shroud: Shadow Dancer | Overflow | Best Served Cold
Concealment: Calculation | Recuperate | Concealing Fate
Smoke Grenade: Poison Grenade | Silhouette | Shade Grenade
Poison Trap: Contamination | Infiltrator | Frostbite Trap
Cold Imbuement: Frozen Heart | Buffered Battery | Crystal Distillation
Shadow Imbuement: Endemic | Dark Dance | Echo
Poison Imbuement: Toxic Touch | Sapper | Corrosive Ring
Shadow Clone: Relentless | Awakening | Sentry
Death Trap: Sudden Death | Death Pit | Explosive Trigger
Rain of Arrows: Monsoon | Flash Flood | Crashing Waves
# Necromancer
Reap: Chilled To the Bone | Cull the Weak | Harvest
Decompose: Rip and Tear | Putrid Burst | Dry Rot
Hemorrhage: Soul Rip | Blood Runs Cold | Blood Boil
Bone Splinters: Bouncing Spines | Bloody Splinter | Shadow Seekers
Bone Spear: Bone Spikes | Blood Spear | Shadow Splitter
Sever: Reaping Lotus | Inexorable Reaper | Cold Pursuit
Blight: Volatile Blood | Whirlpool | Piercing Darkness
Skeleton Mage: Singularity | Gift of Death | Coven
Blood Surge: Bloodbath | You And What Army? | Pins and Needles
Blood Lance: Blood Seeker | Gore Quills | Festering Wound
Corpse Explosion: Bloody Mess | Miasma | Shrapnel
Skeleton Warrior: Master of Puppets | Service and Sacrifice | Litany of Death
Corpse Tendrils: Bitter Harvest | Get Over Here! | Jaws of Death
Iron Maiden: Schadenfreude | Torture Artist | Blood Maiden
Decrepify: Dizzying Curse | Life Tap | Unholy Frenzy
Bone Spirit: Poltergeists | Unfinished Business | Astral Projection
Golem: Gravebloom | Fel Gluttony | Gargantua
Blood Mist: Blood Transfusion | Blood Rush | Devouring Mist
Bone Prison: Bramble | Plunging Darkness | Life Imprisonment
Soulrift: Distilled Anima | Soul Vortex | Frozen Wasteland
Bone Storm: Roll the Bones | Shadow and Bone | Hungry Cyclone
Army of the Dead: Dead Cold | Pile the Bodies | Unyielding Commander
Blood Wave: Tides of Blood | Path of Darkness | Hematolagnia
# Spiritborn
Thunderspike: Infected Ground | Lightning Dancer | Lightning's Grip
Thrash: Storm Conjurer | Crashing and Thrashing | Wanton Rampage
Withering Fist: Shared Suffering | Precision Strike | Fist of the Forest
Rock Splitter: Shattered Stone | Unbreakable | Inner Ferocity
Crushing Hand: Unrelenting Assault | Heavy Hitter | 100 Crushing Hands
Quill Volley: Volatile Feathers | Quill Command | Claw Volley
Rake: Spirit Jaguar | Grasping Claw | Simian Swipe
Stinger: Potent Sting | Unleash the Swarm | Nimbostratal Strike
Vortex: Overcharged | 1000 Year Storm | Insect Swarm
Soar: Free Bird | Eye of the Storm | Jaguar's Execution
Ravager: Carnage | Flurry of Claws | Strength of the Forest
Toxic Skin: Erupting Skin | Skuttle Bug | Fiery Soul
Armored Hide: Force Of Nature | Trampled Under Foot | Ferocious Meal
Concussive Stomp: Debilitate | Crushing Blow | Crackling Earth
Counterattack: Controlled Reflection | Asymmetrical Warfare | Counterattack of the Swarm
Scourge: Hive Mind | Scourge Commander | The Beast Within
Rushing Claw: Evolving Claws | Colossal Claw | Evasive Swipe
Touch of Death: Erupting Swarm | Swarm of Swarms | Touch of Lightning
Payback: Break Free | Wrath of the Gorilla | Insidious Retribution
Razor Wings: Wing Storm | Flock of Feathers | Brutal Blast
The Hunter: Relentless Pursuit | Shredder | Push and Pounce
The Protector: Canopy Shelter | Brutal Barrage | The Infected Forest
The Seeker: Stormbringer | Lone Seeker | Tag Team
The Devourer: Spew Putrefaction | Blast of Bile | Sky and Soil
# Warlock
Command Fallen: Mega Lunatic | Meat Shields | Fallen Rush
Molten Bomb: Brimstone Mortar | Demon Turret | Cluster Bomb
Doom: Contagion | Jailer | Doomfire Ritual
Hellion Sting: Multi-Strike | Tail Spikes | Demonic Swipe
Bombardment: Brutality | Demon Mangler | Endless Barrage
Hell Fracture: Lava Fissures | Eruption | Ruptured Abyss
Umbral Chains: Chain Burst | Epicenter | Chain Whips
Blazing Scream: Skull Splitter | Orbital Scream | Abyssal Oppression
Dread Claws: Cascading Dread | Enveloping Terror | Ravenous Jaws
Wall of Agony: Fallen Army | Encircle | Waller
Tortured Wretch: Death Saws | Punching Bag | Domination
Dark Prison: Tripwire | Calamity Cage | Chain Aura
Nether Step: Portals | Gloomwalker | Shadow Recall
Rampage: Shockwave | Abyssal Titan | Demonic Smash
Infernal Breath: Demonic Breath | Explosive Death | Abyssal Torrent
Tyrant's Grasp: Demonic Grasp | Inescapable Grapple | Abyssal Pit
Profane Sentinel: Focused Glare | Sentry | Demonic Sight
Sigil of Summons: Feeding Frenzy | Summon Succubus | Summon Hellwyrm
Sigil of Subversion: Infiltration Trails | Seekers | Sigil of Lava
Sigil of Chaos: Diabolic Rebuke | Hellfire Aura | Sigil of Smoke
Fiend of Abaddon: Spiteful Enrage | Abyssal Colossus | Vanguard of Flames
Apocalypse: Armageddon Ritual | Annihilation | Minefield
Terror Swarm: Nightmare | Devouring Swarm | Searing Infestation
Metamorphosis: Sin Demon | Destruction Demon | Terror Demon
"""


def _slug(text):
    text = text.casefold().replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def _majors():
    out = {}
    for line in MAJOR_TEXT.splitlines():
        if ":" in line and not line.startswith("#"):
            skill, names = line.split(":", 1)
            out[_slug(skill)] = {_slug(n) for n in names.split("|")}
    return out


MAJORS = _majors()


def pick_kind(parent, slug):
    """"free" (a modifier that costs no point), "major" or "minor" for a node on a skill.
    parent and slug are Mobalytics slugs: storm-strike, storm-strike-chain-reaction."""
    tail = slug[len(parent) + 1:] if slug.startswith(parent + "-") else slug
    if tail in FREE:
        return "free"
    majors = MAJORS.get(parent)
    if majors is None:
        return "upgrade"           # a skill we have no names for
    return "major" if tail in majors else "minor"
