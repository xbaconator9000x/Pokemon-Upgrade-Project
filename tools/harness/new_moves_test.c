// The moves of upc/new_moves.py in the engine's own test runner; tools/harness/test_new_abilities.sh puts them in and runs it.
#include "global.h"
#include "test/battle.h"

SINGLE_BATTLE_TEST("UPC moves: Sonic Slash is stronger for a faster user", s16 damage)
{
    u32 speed;
    PARAMETRIZE { speed = 10; }
    PARAMETRIZE { speed = 400; }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Speed(speed); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(100); }
    } WHEN {
        TURN { MOVE(player, MOVE_UPC_SONIC_SLASH); }
    } SCENE {
        HP_BAR(opponent, captureDamage: &results[i].damage);
    } FINALLY {
        EXPECT_GT(results[1].damage, 2 * results[0].damage);
    }
}

SINGLE_BATTLE_TEST("UPC moves: Draco Barrage hits a Fairy type and hurts the user")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET);
        OPPONENT(SPECIES_CLEFABLE);
    } WHEN {
        TURN { MOVE(player, MOVE_UPC_DRACO_BARRAGE); }
    } SCENE {
        HP_BAR(opponent);
        HP_BAR(player);
    }
}

SINGLE_BATTLE_TEST("UPC moves: Draco Barrage uses the stronger attack")
{
    u32 attack, spAttack;
    PARAMETRIZE { attack = 200; spAttack = 100; }
    PARAMETRIZE { attack = 100; spAttack = 200; }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Attack(attack); SpAttack(spAttack); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(player, MOVE_UPC_DRACO_BARRAGE); MOVE(opponent, attack > spAttack ? MOVE_COUNTER : MOVE_MIRROR_COAT); }
    } SCENE {
        HP_BAR(opponent);
        HP_BAR(player);
        HP_BAR(player);
    }
}

SINGLE_BATTLE_TEST("UPC moves: Ad Nihilo clears the target's stat changes")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET);
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(opponent, MOVE_SWORDS_DANCE); }
        TURN { MOVE(player, MOVE_UPC_AD_NIHILO); }
    } SCENE {
        HP_BAR(opponent);
    } THEN {
        EXPECT_EQ(opponent->statStages[STAT_ATK], DEFAULT_STAT_STAGE);
    }
}

SINGLE_BATTLE_TEST("UPC moves: Star Drop does the user's level in damage")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Level(37); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(player, MOVE_UPC_STAR_DROP); }
    } SCENE {
        HP_BAR(opponent, damage: 37);
    }
}

SINGLE_BATTLE_TEST("UPC moves: Chain Killer, Harvest Party and Leading Blow do twice as much to a target with a status", s16 damage)
{
    enum Move move;
    u32 status;
    PARAMETRIZE { move = MOVE_UPC_CHAIN_KILLER; status = STATUS1_NONE; }
    PARAMETRIZE { move = MOVE_UPC_CHAIN_KILLER; status = STATUS1_PARALYSIS; }
    PARAMETRIZE { move = MOVE_UPC_HARVEST_PARTY; status = STATUS1_POISON; }
    PARAMETRIZE { move = MOVE_UPC_LEADING_BLOW; status = STATUS1_BURN; }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET);
        OPPONENT(SPECIES_WOBBUFFET) { Status1(status); }
    } WHEN {
        TURN { MOVE(player, move); }
    } SCENE {
        HP_BAR(opponent, captureDamage: &results[i].damage);
    } FINALLY {
        for (u32 j = 1; j < 4; j++)
            EXPECT_MUL_EQ(results[0].damage, Q_4_12(2.0), results[j].damage);
    }
}

SINGLE_BATTLE_TEST("UPC moves: Titan Killer is weaker the less HP is left; Royal Order stronger the more stats are up", s16 damage)
{
    enum Move move, before;
    u32 hp;
    PARAMETRIZE { move = MOVE_UPC_TITAN_KILLER; before = MOVE_CELEBRATE; hp = 200; }
    PARAMETRIZE { move = MOVE_UPC_TITAN_KILLER; before = MOVE_CELEBRATE; hp = 400; }
    PARAMETRIZE { move = MOVE_UPC_ROYAL_ORDER; before = MOVE_CELEBRATE; hp = 400; }
    PARAMETRIZE { move = MOVE_UPC_ROYAL_ORDER; before = MOVE_SWORDS_DANCE; hp = 400; }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET);
        OPPONENT(SPECIES_WOBBUFFET) { HP(hp); MaxHP(400); }
    } WHEN {
        TURN { MOVE(opponent, before); }
        TURN { MOVE(player, move); }
    } SCENE {
        HP_BAR(opponent, captureDamage: &results[i].damage);
    } FINALLY {
        EXPECT_GT(results[1].damage, results[0].damage);
        EXPECT_GT(results[3].damage, results[2].damage);
    }
}

DOUBLE_BATTLE_TEST("UPC moves: Weird Potion heals a partner like Pollen Puff", s16 hp)
{
    enum Move move;
    PARAMETRIZE { move = MOVE_POLLEN_PUFF; }
    PARAMETRIZE { move = MOVE_UPC_WEIRD_POTION; }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET);
        PLAYER(SPECIES_WYNAUT) { HP(10); MaxHP(100); }
        OPPONENT(SPECIES_WOBBUFFET);
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(playerLeft, move, target: playerRight); }
    } THEN {
        results[i].hp = playerRight->hp;
        EXPECT_GT(playerRight->hp, 40);
    } FINALLY {
        EXPECT_EQ(results[0].hp, results[1].hp);
    }
}

DOUBLE_BATTLE_TEST("UPC moves: a team's stats, and the partner's own")
{
    enum Move move;
    PARAMETRIZE { move = MOVE_UPC_CHIME_BOOST; }
    PARAMETRIZE { move = MOVE_UPC_SUMMER_TANGO; }
    PARAMETRIZE { move = MOVE_UPC_SPRING_TANGO; }
    PARAMETRIZE { move = MOVE_UPC_BRIGHT_SONG; }
    PARAMETRIZE { move = MOVE_UPC_LIFE_BALLAD; }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Status1(STATUS1_POISON); }
        PLAYER(SPECIES_WYNAUT) { Status1(STATUS1_POISON); }
        OPPONENT(SPECIES_WOBBUFFET);
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(playerLeft, move); }
    } THEN {
#define UP(mon, stat) (mon->statStages[stat] - DEFAULT_STAT_STAGE)
        EXPECT_EQ(UP(playerLeft, STAT_SPEED), move == MOVE_UPC_CHIME_BOOST ? 2 : move == MOVE_UPC_SPRING_TANGO || move == MOVE_UPC_LIFE_BALLAD);
        EXPECT_EQ(UP(playerRight, STAT_SPEED), move == MOVE_UPC_CHIME_BOOST ? 2 : move == MOVE_UPC_BRIGHT_SONG || move == MOVE_UPC_LIFE_BALLAD);
        EXPECT_EQ(UP(playerLeft, STAT_EVASION), move == MOVE_UPC_SUMMER_TANGO);
        EXPECT_EQ(UP(playerLeft, STAT_ATK), 0);
        EXPECT_EQ(UP(playerRight, STAT_ATK), move == MOVE_UPC_SUMMER_TANGO);
        EXPECT_EQ(UP(playerRight, STAT_SPATK), move == MOVE_UPC_SUMMER_TANGO);
        EXPECT_EQ(UP(playerRight, STAT_DEF), move == MOVE_UPC_SPRING_TANGO);
        EXPECT_EQ(UP(playerRight, STAT_SPDEF), move == MOVE_UPC_SPRING_TANGO);
        EXPECT_EQ(UP(playerLeft, STAT_ACC), move == MOVE_UPC_BRIGHT_SONG ? 2 : 0);
        EXPECT_EQ(UP(playerRight, STAT_ACC), move == MOVE_UPC_BRIGHT_SONG ? 2 : 0);
        EXPECT_EQ(playerRight->status1 == STATUS1_NONE, move == MOVE_UPC_LIFE_BALLAD);
    }
}

SINGLE_BATTLE_TEST("UPC moves: Life Control and Waking Chakra raise Speed; Kumogakure costs half the HP")
{
    enum Move move;
    PARAMETRIZE { move = MOVE_UPC_LIFE_CONTROL; }
    PARAMETRIZE { move = MOVE_UPC_WAKING_CHAKRA; }
    PARAMETRIZE { move = MOVE_UPC_KUMOGAKURE; }
    PARAMETRIZE { move = MOVE_UPC_BRIGHT_SONG; }
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { HP(200); MaxHP(320); }
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(player, move); }
    } THEN {
        EXPECT_EQ(UP(player, STAT_SPEED), move == MOVE_UPC_LIFE_CONTROL || move == MOVE_UPC_WAKING_CHAKRA);
        EXPECT_EQ(UP(player, STAT_EVASION), move == MOVE_UPC_KUMOGAKURE ? 2 : 0);
        EXPECT_EQ(player->hp, move == MOVE_UPC_LIFE_CONTROL ? 320 : move == MOVE_UPC_WAKING_CHAKRA ? 220 : move == MOVE_UPC_KUMOGAKURE ? 40 : 200);
    }
}

DOUBLE_BATTLE_TEST("UPC moves: Shogun Decoy draws the attacks")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Speed(100); }
        PLAYER(SPECIES_WYNAUT) { Speed(1); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(10); }
        OPPONENT(SPECIES_WOBBUFFET) { Speed(9); }
    } WHEN {
        TURN { MOVE(playerLeft, MOVE_UPC_SHOGUN_DECOY); MOVE(opponentLeft, MOVE_SCRATCH, target: playerRight); }
    } SCENE {
        HP_BAR(playerLeft);
        NOT HP_BAR(playerRight);
    } THEN {
        EXPECT_EQ(UP(playerLeft, STAT_ATK), 1);
        EXPECT_EQ(UP(playerLeft, STAT_DEF), 1);
    }
}

DOUBLE_BATTLE_TEST("UPC moves: Warding Mist cures the party")
{
    GIVEN {
        PLAYER(SPECIES_WOBBUFFET) { Status1(STATUS1_POISON); }
        PLAYER(SPECIES_WYNAUT) { Status1(STATUS1_BURN); }
        OPPONENT(SPECIES_WOBBUFFET);
        OPPONENT(SPECIES_WOBBUFFET);
    } WHEN {
        TURN { MOVE(playerLeft, MOVE_UPC_WARDING_MIST); }
    } THEN {
        EXPECT_EQ(playerLeft->status1, STATUS1_NONE);
        EXPECT_EQ(playerRight->status1, STATUS1_NONE);
    }
}
