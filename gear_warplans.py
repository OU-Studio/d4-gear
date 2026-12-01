"""The War Plans every build shows on the panel's War Plans tab.

They are the same for every class and build, so they are written here rather than
imported. Taken from d4builds' Ball Lightning Sorcerer endgame guide (Season 16):
each War Plan, its picks in the order to take them, their rank and what they do.
To change them, edit this list.
"""

WAR_PLANS = [{'name': 'War Plan Tactics',
  'points': 12,
  'picks': [{'name': 'Helltide',
             'rank': 3,
             'max': 3,
             'text': 'Increases the chance that Helltide activity nodes can appear by '
                     '600%.'},
            {'name': 'Greater Helltide',
             'rank': 3,
             'max': 3,
             'text': 'Helltide activity nodes have a higher chance to roll as Greater '
                     'Helltide.'},
            {'name': 'Activity Key Rewards',
             'rank': 3,
             'max': 3,
             'text': 'Increases the chance the War Plan rewards are Activity Keys by '
                     '150%.'},
            {'name': 'Lair Bosses',
             'rank': 3,
             'max': 3,
             'text': 'Increases the chance that Lair Bosses activity nodes can appear by '
                     '600%.'}]},
 {'name': 'Whispers',
  'points': 7,
  'picks': [{'name': 'Tree of Plenty',
             'rank': 1,
             'max': 1,
             'text': 'The Tree offers a fourth Whisper Cache choice.'},
            {'name': 'Fortune or Famine',
             'rank': 1,
             'max': 1,
             'text': 'Whisper Caches from the Tree of Whispers are always at least of '
                     'Ancestral Quality... or Junk.'},
            {'name': 'Wisdom of Whispers',
             'rank': 1,
             'max': 1,
             'text': 'Gain 50% more Experience Orbs in Whisper Caches.'},
            {'name': 'Chaotic Favor',
             'rank': 1,
             'max': 1,
             'text': 'Completing a Whisper has a small chance to award a Collection of '
                     'Chaos.'},
            {'name': 'Resplendent Favor',
             'rank': 1,
             'max': 1,
             'text': 'Each Whisper Cache has a chance to drop a Resplendent Spark.'},
            {'name': 'Grim Retribution',
             'rank': 1,
             'max': 1,
             'text': 'Completing a Whisper has a chance to trigger a Whisper Ambush.\n'
                     'These enemies have a chance to burst out the contents of a '
                     'Collection of Chaos when slain.'},
            {'name': 'Colossal Foe',
             'rank': 1,
             'max': 1,
             'text': 'Whisper Ambushes sometimes include Bosses.\n'
                     'These Bosses will always burst out the contents of a Greater '
                     'Collection of Chaos when slain.'}]},
 {'name': 'Nightmare Dungeons',
  'points': 7,
  'picks': [{'name': 'Waking Spoils',
             'rank': 1,
             'max': 1,
             'text': "After completing a Nightmare Dungeon, a War's Bounty Chest will "
                     'spawn that grants additional rewards.'},
            {'name': 'Gauntlet',
             'rank': 1,
             'max': 1,
             'text': 'While in a Nightmare Dungeon, slaying an enemy while empowered by a '
                     'Shrine traps their soul within you.\n'
                     'When the Shrine buff expires, all trapped souls escape and spawn '
                     'around you as renewed enemies.'},
            {'name': 'Nemesis',
             'rank': 1,
             'max': 1,
             'text': 'Activating a Shrine in a Nightmare Dungeon causes up to 7 Elites to '
                     'ambush you.'},
            {'name': 'Dread Revival',
             'rank': 1,
             'max': 1,
             'text': 'Bosses in Nightmare Dungeons have a chance to revive when slain.'},
            {'name': 'Goblinfall',
             'rank': 1,
             'max': 1,
             'text': 'Treasure Goblins have a small chance to drop a Nightmare Sigil with '
                     'the Treasure Breach affix.'},
            {'name': 'Horadric Hunter',
             'rank': 1,
             'max': 1,
             'text': 'Kill 30 Elites across Nightmare Dungeons to reveal a Horadric Altar. '
                     'Activating it results in one of the following outcomes:\n'
                     '• Summon Elites\n'
                     '• Summon Treasure Goblins\n'
                     '• Summon The Butcher\n'
                     '• Gain Riches\n'
                     '• Terrible Misfortune'},
            {'name': 'Cipher Maps',
             'rank': 1,
             'max': 1,
             'text': 'Whenever you would reveal a Horadric Altar, you reveal 2 instead.'}]},
 {'name': 'Helltides',
  'points': 7,
  'picks': [{'name': 'Hellmouth',
             'rank': 1,
             'max': 1,
             'text': 'When a Hellwyrm emerges, it unleashes one of the following:\n'
                     '• A Chaos Rift, which releases varied rewards upon collapse.\n'
                     '• Maggots, which burst out Experience Orbs when slain.\n'
                     '• Bloodseekers, which are more likely to drop Ancestral items when '
                     'slain.'},
            {'name': 'Writhe and Rot',
             'rank': 1,
             'max': 1,
             'text': 'Hellwyrms will always spew Maggots that gain +1 Monster Power.\n'
                     'Sometimes, a Pang of Duriel will also crawl forth. Lair Keys often '
                     'burst out of Pangs of Duriel.'},
            {'name': 'Bursting Brood',
             'rank': 1,
             'max': 1,
             'text': 'Maggots and Pangs of Duriel explode when killed and will often drop '
                     'Boss Trophies.'},
            {'name': 'Wretched Vermin',
             'rank': 1,
             'max': 1,
             'text': 'Demonic Rats will frequently attack you in Helltide.'},
            {'name': 'Fall of the Fell',
             'rank': 1,
             'max': 1,
             'text': 'Harbingers will emerge from falling meteors twice as often, and drop '
                     'twice as many Aberrant Cinders when slain.\n'
                     'Harbingers in Helltide have +1 Monster Power.'},
            {'name': 'Undying Embers',
             'rank': 1,
             'max': 1,
             'text': 'You lose no Aberrant Cinders on death.'},
            {'name': "Hell's Prize",
             'rank': 1,
             'max': 1,
             'text': "Hell's Prize chests will now appear in Helltide.\n"
                     'These chests offer a massive torrent of items for 666 Aberrant '
                     'Cinders.'}]},
 {'name': 'Undercity',
  'points': 7,
  'picks': [{'name': 'Jade Epiphany',
             'rank': 1,
             'max': 1,
             'text': 'When you gain an Attunement level in the Undercity, Experience Orbs '
                     'appear around you.\n'
                     'All enemies within the Undercity have +1 Monster Power.'},
            {'name': 'Last Gasp',
             'rank': 1,
             'max': 1,
             'text': 'Time collected from slain enemies with 5 seconds or less remaining '
                     'in the Undercity doubles the Time earned.'},
            {'name': 'Initiative',
             'rank': 1,
             'max': 1,
             'text': 'When you find the District Boss you gain the Initiative buff, which '
                     'has a duration equal to your remaining Time. Initiative is lost upon '
                     'death.\n'
                     'If you slay the District Boss with Initiative active, you receive '
                     'Tribute rewards as if your Attunement was 2 higher (max 6).\n'
                     'All enemies within the Undercity have +1 Monster Power.'},
            {'name': 'Pathfinder',
             'rank': 1,
             'max': 1,
             'text': 'You receive Tribute rewards as if your Attunement was 1 higher for '
                     'every 15 seconds of Initiative remaining when you slay a District '
                     'Boss (max +4).\n'
                     'Running out of Initiative before the boss is slain fails the run. +1 '
                     'Monster Power.'},
            {'name': 'Finely Tuned',
             'rank': 1,
             'max': 1,
             'text': 'Gain additional Tuning Prisms when completing the Undercity at '
                     'maximum Attunement.\n'
                     'All enemies within the Undercity have +1 Monster Power.'},
            {'name': 'Bauble Day',
             'rank': 1,
             'max': 1,
             'text': 'If you slay a Portal Prankster within the Undercity, the Cabochon '
                     'Merchant will appear after killing the District Boss.\n'
                     'The Cabochon Merchant will sell you Runes and Gems for Gold.'},
            {'name': 'Idols of War',
             'rank': 1,
             'max': 1,
             'text': 'The Ancestral Tribute of Armaments can now drop throughout '
                     'Sanctuary.\n'
                     'This Tribute has a higher chance to drop Ancestral items and has '
                     'additional Bargain choices.'}]},
 {'name': 'Lair Bosses',
  'points': 7,
  'picks': [{'name': "Grigoire's Gambit",
             'rank': 1,
             'max': 1,
             'text': 'After opening a Tortured Gift in Helltides, there is a chance '
                     "Grigoire's knights will ambush you.\n"
                     'When killed in Helltide, they may drop Unique Items available from '
                     'his Hoard Chest.'},
            {'name': 'Two by Two',
             'rank': 1,
             'max': 1,
             'text': 'After opening a Hoard Chest, there is a low chance a Portal will '
                     'open that will take you to the Nemesis Lair, where you will fight '
                     'two Initiate Lair Bosses at the same time.\n'
                     'Slaying both will yield great rewards.'},
            {'name': 'Greater Nemesis',
             'rank': 1,
             'max': 1,
             'text': 'After completing a Nemesis Lair, there is a chance that a portal '
                     'will appear that will take you to a Greater Nemesis Lair. Within '
                     'this heinous place lies two Greater Lair Bosses.\n'
                     'Slaying both bosses will yield great rewards.'},
            {'name': 'Lair of Runes',
             'rank': 1,
             'max': 1,
             'text': 'Lair Bosses have +1 Monster Power.\n'
                     'Lair Bosses have a higher chances of dropping specific Runes.'},
            {'name': 'Lair of Plenty',
             'rank': 1,
             'max': 1,
             'text': 'Lair Bosses have +1 Monster Power.\n'
                     'Gain +1 Hoard Chest when you slay a Lair Boss.'},
            {'name': "Duriel's Invasion",
             'rank': 1,
             'max': 1,
             'text': 'When summoning the Blood Maiden in Helltides, there is a chance '
                     'Duriel can be summoned instead.\n'
                     'Killing Duriel in Helltides can now drop Unique Items from his Hoard '
                     'Chest.'},
            {'name': 'Children of Zir',
             'rank': 1,
             'max': 1,
             'text': "When exploring the Pit, Lord Zir's Bloodseekers can now ambush you.\n"
                     'Killing them in the Pit can now drop Unique Items from his Hoard '
                     'Chest.'}]},
 {'name': 'Infernal Hordes',
  'points': 7,
  'picks': [{'name': 'Method and Madness',
             'rank': 1,
             'max': 1,
             'text': 'Your Infernal Offerings are more likely to share a category with '
                     'your previous choice.'},
            {'name': 'Total Chaos',
             'rank': 1,
             'max': 1,
             'text': 'Chaos Waves appear more frequently.\n'
                     'However, one less Infernal Offering appears each wave.'},
            {'name': 'Bedlam',
             'rank': 1,
             'max': 1,
             'text': 'When you enter a Chaos Wave, gain +50 Aether and all enemies in the '
                     'Infernal Hordes gain +1 Monster Power.'},
            {'name': 'The Black Pact',
             'rank': 1,
             'max': 1,
             'text': 'An ominous altar appears between waves in the Infernal Hordes.\n'
                     'It can be invoked only once, and provides an Infernal Offering that '
                     'shares a category with your previous choice.'},
            {'name': 'Cult of Annihilation',
             'rank': 1,
             'max': 1,
             'text': 'Doomsayers appear during the Infernal Hordes.\n'
                     'Doomsayers are dangerous enemies but also drop Aether.'},
            {'name': 'Scale of Tathamet',
             'rank': 1,
             'max': 1,
             'text': 'Once per wave the Scale of Tathamet may appear, a primordial relic '
                     'that kills all enemies within the Infernal Hordes.'},
            {'name': "Devil's Deal",
             'rank': 1,
             'max': 1,
             'text': 'At the start of the Infernal Hordes, gain an Infernal Challenge.\n'
                     'Completing the Infernal Challenge will grant +200 Aether.'}]},
 {'name': 'Pits',
  'points': 7,
  'picks': [{'name': "Choron's Haste",
             'rank': 1,
             'max': 1,
             'text': 'The Pit gains the Haste Mastery objective.\n'
                     'When you kill the Guardian gain +1 Glyph Upgrade Chance for every 5 '
                     'minutes left on the Timer.'},
            {'name': 'Heart of Stone',
             'rank': 1,
             'max': 1,
             'text': 'Begin The Pit carrying the Heart of Stone, a fragile relic that is '
                     'dropped after taking sustained damage and breaks after dropping 10 '
                     'times.\n'
                     'While you carry it, enemies can drop bonus Progress Orbs.\n'
                     "After slaying the Guardian, Choron's Pedestal appears. Deposit the "
                     'Heart of Stone within to gain +1 Glyph Upgrade Chance.'},
            {'name': 'Cursed Merchant',
             'rank': 1,
             'max': 1,
             'text': 'The Cursed Merchant has a chance to appear when completing the Pit.\n'
                     'The Cursed Merchant will sell Equipment for Artificers Stones.'},
            {'name': 'Cursed Offerings',
             'rank': 1,
             'max': 1,
             'text': 'Cursed Machines have a chance to appear while exploring the Pit.\n'
                     'Cursed Machines cost Artificers Stones to activate. Activating one '
                     'will grant you valuable materials and attract vicious enemies.\n'
                     'The more Cursed Machines you find in a single Pit run, the more '
                     'lucrative the rewards will become.'},
            {'name': "Choron's Blessing",
             'rank': 1,
             'max': 1,
             'text': 'Gain +1 Glyph Upgrade Chance for completing The Pit.'},
            {'name': 'Damned Thieves',
             'rank': 1,
             'max': 1,
             'text': 'Orb Thieves have a chance to spawn in The Pit.\n'
                     'Orb Thieves drop an immense amount of Progress Orbs when killed, but '
                     'leave a trail of Traps in their wake.'},
            {'name': 'Pit Butcher',
             'rank': 1,
             'max': 1,
             'text': 'The Butcher has a chance to appear anywhere in The Pit.\n'
                     'The Butcher is a Guardian and killing him will complete the run.\n'
                     'However, you fail the run if he kills any player.'}]},
 {'name': "Tyrael's Boons",
  'points': 132,
  'picks': [{'name': 'Scent of Gold',
             'rank': 1,
             'max': 1,
             'text': 'Increases the amount of Gold you find by 25%.'},
            {'name': 'Material Desires',
             'rank': 3,
             'max': 3,
             'text': 'Increases the amount of Horadric Cube Materials you find by 45%.'},
            {'name': 'Diamonds in the Dirt',
             'rank': 3,
             'max': 3,
             'text': 'Increases the amount of Gem Fragments you find by 45%.'},
            {'name': 'Legendary Luck',
             'rank': 1,
             'max': 1,
             'text': 'Increases the chance of finding a Legendary Item by 50%.'},
            {'name': 'Merchant of Mystery',
             'rank': 1,
             'max': 1,
             'text': 'Master Mercer, a new vendor selling Archetype Caches for Forgotten '
                     'Souls, is added to Temis and Gae Kul in Torment Difficulty.'},
            {'name': 'Curious Addition',
             'rank': 1,
             'max': 1,
             'text': 'Adds a new entry to the Purveyor of Curiosities that is not slot '
                     'targeted, but has a much higher chance of being Unique or '
                     'Legendary.'},
            {'name': 'Quality Seals',
             'rank': 3,
             'max': 3,
             'text': 'Adds a new entry that grants Horadric Seals up to Legendary Rarity.'},
            {'name': 'Good Luck Charms',
             'rank': 3,
             'max': 3,
             'text': 'Adds a new entry that grants Charms up to Unique or Set Rarity.'},
            {'name': 'Premium Purveyor',
             'rank': 1,
             'max': 1,
             'text': 'Purveyor of Curiosities is three times more expensive, but Ancestral '
                     'Items are much more likely.'},
            {'name': 'Word of Power',
             'rank': 3,
             'max': 3,
             'text': "Master Mercer's stock now includes a Rune Cache containing 3 Runes "
                     'with up to a Legenary quality.'},
            {'name': 'Crown Jewel',
             'rank': 3,
             'max': 3,
             'text': "Master Mercer's stock now includes a Gem Cache that contains three "
                     'Gems with up to Grand quality.'},
            {'name': 'Exquisite Item',
             'rank': 1,
             'max': 1,
             'text': "Master Mercer's stock now includes a guaranteed Ancestral Archetype "
                     'Cache.'},
            {'name': 'Trash for Treasure',
             'rank': 1,
             'max': 1,
             'text': 'Transmuting materials at the Alchemist costs 30% less.'},
            {'name': 'Spare Parts',
             'rank': 3,
             'max': 3,
             'text': 'Champions and Elites have a high chance to drop a burst of Salvage '
                     'Materials.'},
            {'name': 'Obducite Pillager',
             'rank': 3,
             'max': 3,
             'text': 'Champions and Elites have a high chance to drop a burst of '
                     'Obducite.'},
            {'name': 'Magic in the Metal',
             'rank': 1,
             'max': 1,
             'text': 'Ancestral Unique Items have a chance to grant Scrolls of Restoration '
                     'on salvage. The Greater Temper recipe is added to the Horadric '
                     'Cube.'},
            {'name': 'Lessons in Victory',
             'rank': 25,
             'max': 25,
             'text': 'Kills grant 100% more Experience.'},
            {'name': 'Two for One',
             'rank': 25,
             'max': 25,
             'text': 'Increases the chance of receiving a second item when purchasing from '
                     'the Purveyor of Curiosities by 25%.'},
            {'name': 'Blessed Antiquities',
             'rank': 25,
             'max': 25,
             'text': "The Vendor's chance to stock Ancestral Archetype Caches is increased "
                     'by 10.0%.'},
            {'name': 'Forgotten and Found',
             'rank': 25,
             'max': 25,
             'text': 'Increases the amount of Forgotten Souls you find by 25%.'}]}]
