# Hard mode: how the teams are made

`--hard-generate` on the command line, "Hard mode" in the app. The normal trainers are not changed: Hard is a second copy of each, picked
when a new game starts and kept for that save. No level caps, no limits on the player.

The rules follow the design guide Wade wrote for his Jessie & James Hard mode ("Hard Mode Team Generator: Design Guide", 27 December 2026).
That guide has bosses built by hand. The converter has to work on any hack, so here the same rules build them. The code is
`upc/hard_teams.py`; the scales (levels, IVs, items by level) are in `upc/hard_generate.py`.

## Who the trainer is comes first

Before anything is chosen, the builder writes down what makes the trainer that trainer: the types most of the team shares, the species lines,
the moves the hack's author picked, and the ace (the last Pokemon). For an ordinary trainer with one or two Pokemon, what the rest of that
class uses in the same hack counts too. Then:

- Every Pokemon the author gave stays, in the same order, and the ace stays last. One exception: a major trainer does not bring two of a
  line. The last of them stays and grows up when its level allows it (FireRed's Giovanni ends on a Rhydon), the other makes room for
  something new. A team the author filled to six, or made of one line on purpose, is left alone.
- Moves the author picked stay. Only a major trainer loses any: filler (Growl, Tail Whip and the like), one-hit KO moves, and an attack that
  the same Pokemon has a much better version of.
- Pokemon with only their level-up moves get a new set.
- Items, abilities, natures and EVs the author gave stay.
- New members must share the trainer's types, and a major trainer's main type as long as there is anyone who has it: Brock is Rock, so no
  Numel for being part Ground. The rest of the gym helps to tell which type is the main one.
- They live around the trainer first: the closer a Pokemon is met in the wild (by roads and doors from the trainer's map), the better, then
  what the other trainers of the same place use, then the rest of the hack. Never a line that is on the team already, never one met only much
  later in the game, never a second starter. At a stage that fits the level, about as strong as the rest. No legendaries.
- When the script only lets you in with one, two or three Pokemon, the trainer gets no more than that. "Same teams" (`--hard-generate own`) adds nobody.

Major trainers are gym leaders, the Elite Four, champions, rivals and team bosses. A trainer with a plain class counts too when the author gave
it a full team with chosen moves, or the engine's cleverest AI.

## What the team wants to do

One plan per major trainer, whichever the team is closest to already: rain, sun, sand, snow, trick room, hazards, offence, stall or balance.
The plan decides who brings the weather or lays Spikes, which abilities are picked, and which new member helps most. New members are also
judged by what the team is weak to.

## Sets

Role sets (set-up sweeper, wallbreaker, bulky support, stall and so on) come from Pokemon Showdown's random battle data, which is free to use
(MIT licence). Smogon's written analyses are not used because their licence does not allow it. A set is only considered when the Pokemon can
learn its moves by that level. Each possible four moves is scored for:

- its own types, coverage, and above all hitting what walls it
- set-up that matches the side it attacks from
- one hazard layer and one weather move per team
- no two attacks of a type, one move at most that cannot be stopped (Thrash, Outrage), no recoil when there is something else
- a small cost for moves half the game already has (Earthquake, Ice Beam and so on), so trainers differ
- a cost for doing the same as a team mate of the same species

Not used: Hyper Beam, Dream Eater, Focus Punch, Fly, Dig and other moves the AI plays badly. Solar Beam only on a sun team. Pikachu's line
attacks from the special side.

A few ordinary trainers with one strong Pokemon get a full set as well (the guide's "sleepers", about one in three of them).

## Teams by hand

`upc/data/hard_curated/` holds teams written for one hack, a text file each; the top of `upc/hard_curated.py` says how to write them. A team
is only used when the trainer's constant, name and original team all match, so another hack never gets it. They pass by the steps above except
for natures, EVs and missing items.

Pokemon Ash Gray has one: 68 fights (gym leaders, Orange Crew, Jessie and James, Butch and Cassidy, Mewtwo's clones, the League, one-episode
trainers), after the show. What is not from the show is marked in the file. They may use moves the species only learns in later games, which
your own Pokemon in that hack may not get. The test checks that the species can learn each of them somewhere.

## Numbers

| | Ordinary trainers | Major trainers |
|---|---|---|
| Levels | +12 % | +15 % |
| IVs | by level | 31 |
| EVs | from level 40, 128 in two stats | from level 20, growing to 252 / 252 / 6 at 40 |
| Team size | one more from 16, two more from 40, up to 5 | at least 3, 4, 5, 6 as the levels go 18, 28, 38 |
| Held items | berries, a type booster from 30 | matched to the set; Focus Sash, Eviolite, Life Orb and one Choice item late |
| Battle items | a potion for the level, Full Heal, an X item for the side the team's best attacks are on | a second potion |

## The AI

Radical Red's own source is not public. It is built on the Complete FireRed Upgrade, whose AI is, and its trainer table shows how it is used:
574 ordinary trainers have AI value 1 and 168 major ones have 7. What that engine's AI does, and what does it here:

| Complete FireRed Upgrade | Expansion |
|---|---|
| knows your moves, items and abilities | Omniscient (ordinary trainers: Move Omniscience) |
| judges moves by damage and effect | Basic Trainer, inside Smart Trainer |
| predicts your next move and your switches | Prediction |
| swaps to absorb a move, avoid a KO, escape bad status, save a sweeper | Smart Switching, Smart Mon Choices |
| notices endless switching | PP Stall Prevention, inside Smart Trainer |

Major trainers with three or more Pokemon also keep their ace for last. Ordinary trainers only switch cleverly from level 40. "Risky" and
"Prefer Highest Damage Move" are left out, as the guide asks, and so is "Force Setup First Turn". It is the same idea of play, not a copy: the two
engines score moves differently.

Hacks with their own Hard teams (Jessie & James QoL) keep them. Their two AI kinds now map to the same two rows.

## Checks

The builder checks every finished team (`lint` in the report): nothing the author gave is lost, the ace is still the ace, every move can be
learnt, no banned moves, set-up matches the attacks, the nature does not lower a stat in use, EVs add up, no held item twice, no hazards beside
a trapper. A handful of young Pokemon with very few moves can still end up with two attacks of a type; those are listed.

Where the Light Ball is concerned, this engine only lets Pikachu use it. Raichu and Pichu get a Magnet or another item instead.
