from upc import options, trade_evos as t

FAMILIES = """    [SPECIES_KADABRA] =
    {
        .evolutions = EVOLUTION({EVO_TRADE, 0, SPECIES_ALAKAZAM},
                                {EVO_ITEM, ITEM_LINKING_CORD, SPECIES_ALAKAZAM}),
    },
    [SPECIES_MACHOKE] =
    {
        .evolutions = EVOLUTION({EVO_TRADE, 0, SPECIES_MACHAMP}),
    },
    [SPECIES_HAUNTER] =
    {
        .evolutions = EVOLUTION({EVO_LEVEL, 40, SPECIES_GENGAR}),
    },
    [SPECIES_SLOWPOKE] =
    {
        .evolutions = EVOLUTION({EVO_LEVEL, 37, SPECIES_SLOWBRO}
                            #if P_GEN_2_CROSS_EVOS
                                ,{EVO_TRADE, 0, SPECIES_SLOWKING, CONDITIONS({IF_HOLD_ITEM, ITEM_KINGS_ROCK})}
                            #endif
                            ),
    },
    [SPECIES_KARRABLAST] =
    {
        .evolutions = EVOLUTION({EVO_TRADE, 0, SPECIES_ESCAVALIER, CONDITIONS({IF_TRADE_PARTNER_SPECIES, SPECIES_SHELMET})}),
    },
"""


def tree(tmp_path):
    for f, text in {
        "src/data/pokemon/species_info/gen_1_families.h": FAMILIES, "include/config/item.h": "#define I_USE_EVO_HELD_ITEMS_FROM_BAG   FALSE       // x\n",
        "data/maps/Celadon_Frlg/scripts.inc": "A::\n\tpokemart Stones\n\tend\nStones::\n\t.2byte ITEM_FIRE_STONE\n\t.2byte ITEM_LEAF_STONE\n\t.2byte ITEM_NONE\n",
        "data/maps/Pewter_Frlg/scripts.inc": "B::\n\tpokemart Balls\n\tend\nBalls::\n\t.2byte ITEM_ULTRA_BALL\n\tpokemartlistend\n",
        "data/maps/Lilycove/scripts.inc": "C::\n\tpokemart Hoenn\n\tend\nHoenn::\n\t.2byte ITEM_FIRE_STONE\n\t.2byte ITEM_NONE\n",
    }.items():
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f).write_text(text)
    return tmp_path


def test_by_level(tmp_path):
    r = tree(tmp_path)
    assert options.apply(r, {"trade_evos": "level"}) == ["trade evolutions: 4 also by level"]
    s = (r / "src/data/pokemon/species_info/gen_1_families.h").read_text()
    assert "EVOLUTION({EVO_TRADE, 0, SPECIES_ALAKAZAM}, {EVO_LEVEL, 37, SPECIES_ALAKAZAM}," in s and "{EVO_LEVEL, 37, SPECIES_ESCAVALIER})," in s
    assert "EVOLUTION({EVO_LEVEL, 0, SPECIES_SLOWKING, CONDITIONS({IF_HOLD_ITEM, ITEM_KINGS_ROCK})}, {EVO_LEVEL, 37, SPECIES_SLOWBRO}" in s     # before Slowbro
    assert "EVOLUTION({EVO_LEVEL, 40, SPECIES_GENGAR})" in s                             # the hack's own way stays
    assert t.apply(r, "level").endswith(": this game has none")                          # and not twice


def test_with_the_cord(tmp_path):
    r = tree(tmp_path)
    assert options.apply(r, {"trade_evos": "item"}) == ["trade evolutions: 4 also with an item; the Linking Cord is sold at Stones"]
    s = (r / "src/data/pokemon/species_info/gen_1_families.h").read_text()
    assert s.count("ITEM_LINKING_CORD, SPECIES_ALAKAZAM") == 1 and "{EVO_ITEM, ITEM_LINKING_CORD, SPECIES_MACHAMP}" in s and "{EVO_ITEM, ITEM_KINGS_ROCK, SPECIES_SLOWKING}" in s
    assert "FROM_BAG   TRUE" in (r / "include/config/item.h").read_text()
    assert "ITEM_LEAF_STONE\n\t.2byte ITEM_LINKING_CORD\n\t.2byte ITEM_NONE" in (r / "data/maps/Celadon_Frlg/scripts.inc").read_text()
    assert "CORD" not in (r / "data/maps/Lilycove/scripts.inc").read_text() + (r / "data/maps/Pewter_Frlg/scripts.inc").read_text()
