from upc import surf_blob


def test_takes_the_hacks_frames(tmp_path):
    for d in ("graphics/field_effects/pics", "src/data/field_effects"):
        (tmp_path / d).mkdir(parents=True)
    (tmp_path / "graphics/field_effects/pics/surf_blob.png").write_bytes(b"")
    (tmp_path / "src/data/field_effects/field_effect_objects.h").write_text("".join(
        f"static const union AnimCmd sSurfBlobAnim_Face{w}[] =\n{{\n    ANIMCMD_FRAME({i}, 1),\n    ANIMCMD_JUMP(0),\n}};\n" for i, w in enumerate(("South", "North", "West", "East"))))
    (tmp_path / "src/field_effect_helpers.c").write_text("        " + surf_blob.PALETTE + "\n")
    base = bytes(16) + (0x08000040).to_bytes(4, "little") + bytes(44) + bytes([1]) * surf_blob.SIZE
    hack = base[:64] + bytes([2]) * surf_blob.SIZE
    assert surf_blob.apply(hack, base, "                0x08000040                gObjectEventPic_SurfBlob\n", tmp_path) == ["surfing: the hack's own Pokemon under the player"]
    t = (tmp_path / "src/data/field_effects/field_effect_objects.h").read_text()
    assert "ANIMCMD_FRAME(5, 48, .hFlip = TRUE)" in t and "ANIMCMD_FRAME(3, 48)," in t
