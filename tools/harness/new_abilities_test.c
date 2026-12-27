// The abilities of upc/new_abilities.py in the engine's own test runner. Goes to test/battle/ability/ of an engine that has them all, as
// ABILITY_UPC_<name>; tools/harness/test_new_abilities.sh does that and runs it.
#include "global.h"
#include "test/battle.h"

#define COMPARE(title, abil, moveA, foe, factor)                                                    \
SINGLE_BATTLE_TEST(title, s16 damage)                                                               \
{                                                                                                   \
    enum Ability ability;                                                                           \
    PARAMETRIZE { ability = abil; }                                                                 \
    PARAMETRIZE { ability = ABILITY_BLAZE; }                                                        \
    GIVEN {                                                                                         \
        PLAYER(SPECIES_CHIMCHAR) { Ability(ability); }                                              \
        OPPONENT(foe);                                                                              \
    } WHEN {                                                                                        \
        TURN { MOVE(player, moveA); }                                                               \
    } SCENE {                                                                                       \
        HP_BAR(opponent, captureDamage: &results[i].damage);                                        \
    } FINALLY {                                                                                     \
        EXPECT_MUL_EQ(results[1].damage, Q_4_12(factor), results[0].damage);                        \
    }                                                                                               \
}
COMPARE("UPC Striker: kicks x 1.3", ABILITY_UPC_STRIKER, MOVE_ROLLING_KICK, SPECIES_WOBBUFFET, 1.3)
COMPARE("UPC Striker: nothing for a punch", ABILITY_UPC_STRIKER, MOVE_MEGA_PUNCH, SPECIES_WOBBUFFET, 1.0)
COMPARE("UPC Feline Prowess: special x 2", ABILITY_UPC_FELINEPROWESS, MOVE_SWIFT, SPECIES_WOBBUFFET, 2.0)
COMPARE("UPC Feline Prowess: nothing for a physical move", ABILITY_UPC_FELINEPROWESS, MOVE_SCRATCH, SPECIES_WOBBUFFET, 1.0)
COMPARE("UPC Sage Power: special x 1.5", ABILITY_UPC_SAGEPOWER, MOVE_SWIFT, SPECIES_WOBBUFFET, 1.5)
COMPARE("UPC Bull Rush: x 1.2 in the first turn", ABILITY_UPC_BULLRUSH, MOVE_SCRATCH, SPECIES_WOBBUFFET, 1.2)
COMPARE("UPC Bone Zone: a resisted bone is not", ABILITY_UPC_BONEZONE, MOVE_BONE_CLUB, SPECIES_TANGELA, 2.0)

SINGLE_BATTLE_TEST("UPC Bull Rush: over after the first turn, and faster in it", s16 damage)
{
    enum Ability ability;
    PARAMETRIZE { ability = ABILITY_UPC_BULLRUSH; }
    PARAMETRIZE { ability = ABILITY_BLAZE; }
    GIVEN {
        PLAYER(SPECIES_CHIMCHAR) { Ability(ability); Speed(10); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(12); }
    } WHEN {
        TURN { MOVE(player, MOVE_CELEBRATE); MOVE(opponent, MOVE_CELEBRATE); }
        TURN { MOVE(player, MOVE_SCRATCH); MOVE(opponent, MOVE_CELEBRATE); }
    } SCENE {
        if (ability == ABILITY_UPC_BULLRUSH) {
            ANIMATION(ANIM_TYPE_MOVE, MOVE_CELEBRATE, player);
            ANIMATION(ANIM_TYPE_MOVE, MOVE_CELEBRATE, opponent);
        } else {
            ANIMATION(ANIM_TYPE_MOVE, MOVE_CELEBRATE, opponent);
            ANIMATION(ANIM_TYPE_MOVE, MOVE_CELEBRATE, player);
        }
        ANIMATION(ANIM_TYPE_MOVE, MOVE_CELEBRATE, opponent);
        HP_BAR(opponent, captureDamage: &results[i].damage);
    } FINALLY {
        EXPECT_EQ(results[0].damage, results[1].damage);
    }
}

SINGLE_BATTLE_TEST("UPC Bone Zone: hits what flies and what floats")
{
    enum Species species;
    PARAMETRIZE { species = SPECIES_PIDGEY; }
    PARAMETRIZE { species = SPECIES_GASTLY; }
    GIVEN {
        PLAYER(SPECIES_CUBONE) { Ability(ABILITY_UPC_BONEZONE); }
        OPPONENT(species);
    } WHEN {
        TURN { MOVE(player, MOVE_BONE_CLUB); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_BONE_CLUB, player);
        HP_BAR(opponent);
    }
}

SINGLE_BATTLE_TEST("UPC Bone Zone: Earthquake still misses a bird")
{
    GIVEN {
        PLAYER(SPECIES_CUBONE) { Ability(ABILITY_UPC_BONEZONE); }
        OPPONENT(SPECIES_PIDGEY);
    } WHEN {
        TURN { MOVE(player, MOVE_EARTHQUAKE); }
    } SCENE {
        NOT HP_BAR(opponent);
    }
}

SINGLE_BATTLE_TEST("UPC Sage Power: only the first move picked")
{
    GIVEN {
        PLAYER(SPECIES_CHIMCHAR) { Ability(ABILITY_UPC_SAGEPOWER); Moves(MOVE_SWIFT, MOVE_SCRATCH); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(player, MOVE_SWIFT); }
        TURN { MOVE(player, MOVE_SCRATCH, allowed: FALSE); MOVE(player, MOVE_SWIFT); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_SWIFT, player);
        ANIMATION(ANIM_TYPE_MOVE, MOVE_SWIFT, player);
    }
}

SINGLE_BATTLE_TEST("UPC ORAORAORAORA!: a punch hits again for half")
{
    s16 first, second;
    GIVEN {
        PLAYER(SPECIES_CHIMCHAR) { Ability(ABILITY_UPC_ORAORAORAORA); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(player, MOVE_MEGA_PUNCH); }
    } SCENE {
        HP_BAR(opponent, captureDamage: &first);
        HP_BAR(opponent, captureDamage: &second);
    } THEN {
        EXPECT_MUL_EQ(first, Q_4_12(0.5), second);
    }
}

SINGLE_BATTLE_TEST("UPC ORAORAORAORA!: a kick hits once")
{
    GIVEN {
        PLAYER(SPECIES_CHIMCHAR) { Ability(ABILITY_UPC_ORAORAORAORA); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(player, MOVE_MEGA_KICK); }
    } SCENE {
        HP_BAR(opponent);
        NOT HP_BAR(opponent);
    }
}

SINGLE_BATTLE_TEST("UPC Parasitic Waste: a move that can poison gives back half")
{
    s16 damage, healed;
    GIVEN {
        PLAYER(SPECIES_CHIMCHAR) { Ability(ABILITY_UPC_PARASITICWASTE); HP(1); MaxHP(400); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(player, MOVE_SLUDGE_BOMB); }
    } SCENE {
        HP_BAR(opponent, captureDamage: &damage);
        HP_BAR(player, captureDamage: &healed);
    } THEN {
        EXPECT_MUL_EQ(damage, Q_4_12(-0.5), healed);
    }
}

SINGLE_BATTLE_TEST("UPC Parasitic Waste: Scratch gives back nothing")
{
    GIVEN {
        PLAYER(SPECIES_CHIMCHAR) { Ability(ABILITY_UPC_PARASITICWASTE); HP(1); MaxHP(400); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(player, MOVE_SCRATCH); }
    } SCENE {
        HP_BAR(opponent);
        NOT HP_BAR(player);
    }
}

#define DEFEND(title, abil, moveA, factor)                                                          \
SINGLE_BATTLE_TEST(title, s16 damage)                                                               \
{                                                                                                   \
    enum Ability ability;                                                                           \
    PARAMETRIZE { ability = abil; }                                                                 \
    PARAMETRIZE { ability = ABILITY_BLAZE; }                                                        \
    GIVEN {                                                                                         \
        PLAYER(SPECIES_CHIMCHAR) { Ability(ability); }                                              \
        OPPONENT(SPECIES_WOBBUFFET);                                                                \
    } WHEN {                                                                                        \
        TURN { MOVE(opponent, moveA); }                                                             \
    } SCENE {                                                                                       \
        HP_BAR(player, captureDamage: &results[i].damage);                                          \
    } FINALLY {                                                                                     \
        EXPECT_MUL_EQ(results[1].damage, Q_4_12(factor), results[0].damage);                        \
    }                                                                                               \
}
DEFEND("UPC Primal Armor: a weakness x 0.5", ABILITY_UPC_PRIMALARMOR, MOVE_WATER_GUN, 0.5)
DEFEND("UPC Primal Armor: nothing for a plain hit", ABILITY_UPC_PRIMALARMOR, MOVE_SCRATCH, 1.0)
DEFEND("UPC Portal Power: no contact x 0.75", ABILITY_UPC_PORTALPOWER, MOVE_SWIFT, 0.75)
DEFEND("UPC Portal Power: nothing for contact", ABILITY_UPC_PORTALPOWER, MOVE_SCRATCH, 1.0)

SINGLE_BATTLE_TEST("UPC Mountaineer and Cacophony: no Rock move, no sound")
{
    enum Move move;
    enum Ability ability;
    PARAMETRIZE { move = MOVE_ROCK_SLIDE; ability = ABILITY_UPC_MOUNTAINEER; }
    PARAMETRIZE { move = MOVE_HYPER_VOICE; ability = ABILITY_UPC_CACOPHONY; }
    GIVEN {
        PLAYER(SPECIES_CHIMCHAR) { Ability(ability); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(opponent, move); }
    } SCENE {
        NOT HP_BAR(player);
    }
}

SINGLE_BATTLE_TEST("UPC Mountaineer: no Stealth Rock either")
{
    enum Ability ability;
    PARAMETRIZE { ability = ABILITY_UPC_MOUNTAINEER; }
    PARAMETRIZE { ability = ABILITY_BLAZE; }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET);
        PLAYER(SPECIES_CHIMCHAR) { Ability(ability); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(opponent, MOVE_STEALTH_ROCK); }
        TURN { SWITCH(player, 1); }
    } SCENE {
        if (ability == ABILITY_UPC_MOUNTAINEER)
            NOT HP_BAR(player);
        else
            HP_BAR(player);
    }
}

SINGLE_BATTLE_TEST("UPC Self Sufficient: 1/16 at the end of a turn")
{
    GIVEN {
        PLAYER(SPECIES_CHIMCHAR) { Ability(ABILITY_UPC_SELFSUFFICIENT); HP(100); MaxHP(320); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(opponent, MOVE_CELEBRATE); }
    } SCENE {
        ABILITY_POPUP(player, ABILITY_UPC_SELFSUFFICIENT);
        HP_BAR(player, damage: -20);
    }
}

SINGLE_BATTLE_TEST("UPC Blazing Soul: fire first, at full HP")
{
    u32 hp;
    PARAMETRIZE { hp = 100; }
    PARAMETRIZE { hp = 99; }
    GIVEN {
        PLAYER(SPECIES_CHIMCHAR) { Ability(ABILITY_UPC_BLAZINGSOUL); Speed(1); HP(hp); MaxHP(100); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(100); }
    } WHEN {
        TURN { MOVE(player, MOVE_EMBER); MOVE(opponent, MOVE_CELEBRATE); }
    } SCENE {
        if (hp == 100) {
            ANIMATION(ANIM_TYPE_MOVE, MOVE_EMBER, player);
            ANIMATION(ANIM_TYPE_MOVE, MOVE_CELEBRATE, opponent);
        } else {
            ANIMATION(ANIM_TYPE_MOVE, MOVE_CELEBRATE, opponent);
            ANIMATION(ANIM_TYPE_MOVE, MOVE_EMBER, player);
        }
    }
}

SINGLE_BATTLE_TEST("UPC Phoenix Down: back up once with half its HP")
{
    GIVEN {
        PLAYER(SPECIES_CHIMCHAR) { Ability(ABILITY_UPC_PHOENIXDOWN); HP(1); MaxHP(4); }
        PLAYER(SPECIES_WOBBUFFET);
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(opponent, MOVE_SCRATCH); }
        TURN { MOVE(opponent, MOVE_SCRATCH); SEND_OUT(player, 1); }
    } SCENE {
        HP_BAR(player, hp: 0);
        ABILITY_POPUP(player, ABILITY_UPC_PHOENIXDOWN);
        HP_BAR(player, hp: 2);
        MESSAGE("Chimchar got back up!");
        HP_BAR(player, hp: 0);
        NOT ABILITY_POPUP(player, ABILITY_UPC_PHOENIXDOWN);
        MESSAGE("Chimchar fainted!");
    }
}

SINGLE_BATTLE_TEST("UPC Cold Front: hail when it comes in")
{
    GIVEN {
        PLAYER(SPECIES_CHIMCHAR) { Ability(ABILITY_UPC_COLDFRONT); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { }
    } SCENE {
        ABILITY_POPUP(player, ABILITY_UPC_COLDFRONT);
        HP_BAR(opponent);
    }
}

SINGLE_BATTLE_TEST("UPC Unstable: one stat up, one down")
{
    GIVEN {
        PLAYER(SPECIES_CHIMCHAR) { Ability(ABILITY_UPC_UNSTABLE); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { }
    } SCENE {
        ABILITY_POPUP(player, ABILITY_UPC_UNSTABLE);
        ANIMATION(ANIM_TYPE_GENERAL, B_ANIM_STATS_CHANGE, player);
        ANIMATION(ANIM_TYPE_GENERAL, B_ANIM_STATS_CHANGE, player);
    }
}

SINGLE_BATTLE_TEST("UPC Abyss Grace: accuracy x 1.1")
{
    PASSES_RANDOMLY(99, 100, RNG_ACCURACY);
    GIVEN {
        PLAYER(SPECIES_CHIMCHAR) { Ability(ABILITY_UPC_ABYSSGRACE); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(player, MOVE_ZEN_HEADBUTT); }
    } SCENE {
        HP_BAR(opponent);
    }
}

DOUBLE_BATTLE_TEST("UPC Abyss Grace: for its partner too")
{
    PASSES_RANDOMLY(99, 100, RNG_ACCURACY);
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET);
        PLAYER(SPECIES_CHIMCHAR) { Ability(ABILITY_UPC_ABYSSGRACE); }
        OPPONENT(SPECIES_WOBBUFFET);
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(playerLeft, MOVE_ZEN_HEADBUTT, target: opponentLeft); }
    } SCENE {
        HP_BAR(opponentLeft);
    }
}
