"""Ruby's people and trainers as it drew them, in the files the expansion builds Emerald's from.

Emerald drew some of Ruby's sprites anew (the heroes' clothes, the nurse, Team Magma), under other names in the source. So this goes by what a number shows:
each frame of a Ruby sprite is compared with the frame the expansion shows for the same number."""
from __future__ import annotations

import re
import struct
from pathlib import Path

from . import resolve_interface as ri
from .emerald_base import Ref, name
from .export_learnsets import _diff, _finish
from .export_tilesets import gba_pal_to_jasc, jasc_to_gba_pal, png_to_tiles, read_png, tiles_to_png

OBJ = "src/data/object_events/"
FRONT_PICS, BACK_PICS = 83, ("TRAINER_PIC_BRENDAN", "TRAINER_PIC_MAY", "TRAINER_PIC_WALLY")


class Sheet:
    """A picture of frames, each `w` by `h` tiles."""
    def __init__(self, tree: Path, rel: str, w: int, h: int):
        self.f, self.w, self.h = tree / rel, w, h
        raw = self.f.read_bytes()
        self.cols = read_png(raw)[0] // 8
        self.tiles = bytearray(png_to_tiles(raw))
        self.across = max(1, self.cols // w)
        self.count = self.across * (len(self.tiles) // 32 // self.cols // h)
        self.changed = False

    def _spots(self, i: int):
        x, y = i % self.across * self.w, i // self.across * self.h
        return [32 * ((y + r) * self.cols + x + c) for r in range(self.h) for c in range(self.w)]

    def frame(self, i: int) -> bytes:
        return b"".join(bytes(self.tiles[o:o + 32]) for o in self._spots(i))

    def put(self, i: int, raw: bytes) -> bool:
        if self.frame(i) == raw:
            return False
        for k, o in enumerate(self._spots(i)):
            self.tiles[o:o + 32] = raw[32 * k:32 * k + 32]
        self.changed = True
        return True


def _colours(png: bytes) -> bytes:
    """The colours a picture carries itself, as the game holds them."""
    at = png.index(b"PLTE")
    rgb = png[at + 4:at + 4 + min(48, int.from_bytes(png[at - 4:at], "big"))].ljust(48, b"\0")
    return b"".join(struct.pack("<H", rgb[i] >> 3 | rgb[i + 1] >> 3 << 5 | rgb[i + 2] >> 3 << 10) for i in range(0, 48, 3))


def _pics(tree: Path) -> dict[str, list[str]]:
    """The expansion's sprite -> its picture files (the heroes' are two put together: walking, running)."""
    out = {}
    for n, body in re.findall(r"(gObjectEventPic_\w+)\[\]\s*=\s*INC\w+\((.*?)\);", (tree / OBJ / "object_event_graphics.h").read_text()):
        files = re.findall(r'"(graphics/[^"]+)\.(?:png|4bpp)"', body)
        out[n] = [f + ".png" for f in files]
    return out


def _tables(tree: Path) -> dict[str, list[tuple[str, int]] | str]:
    """sPicTable_X -> (sprite, frame) one by one, or the sprite alone when the frames are taken in order."""
    out: dict[str, list[tuple[str, int]] | str] = {}
    for n, body in re.findall(r"(sPicTable_\w+)\[\]\s*=\s*\{(.*?)\n\};", (tree / OBJ / "object_event_pic_tables.h").read_text(), re.S):
        if m := re.search(r"overworld_ascending_frames\((\w+)", body):
            out[n] = m[1]
        else:
            out[n] = [(p or q, int(i or 0)) for p, i, q in re.findall(r"overworld_frame\((\w+),\s*\d+,\s*\d+,\s*(\d+)\)|obj_frame_tiles\((\w+)\)", body)]
    return out


def objects(ref: Ref, tree: Path, dry: bool = False) -> dict:
    tree, r, rep = Path(tree), ref.hack, {"left": []}
    pics, tables = _pics(tree), _tables(tree)
    info_file = tree / OBJ / "object_event_graphics_info.h"
    infos = info_text = info_file.read_text()
    shows = dict(re.findall(r"\[(OBJ_EVENT_GFX_\w+)\]\s*=\s*&(gObjectEventGraphicsInfo_\w+)", (tree / OBJ / "object_event_graphics_info_pointers.h").read_text()))
    tags = {n: int(v, 16) for n, v in re.findall(r"#define (OBJ_EVENT_PAL_TAG_\w+)\s+(0x[0-9A-Fa-f]+)", (tree / "include/constants/event_objects.h").read_text())}
    tag_name = {v: n for n, v in reversed(list(tags.items()))}
    sheets: dict[str, Sheet] = {}
    done: dict[str, int] = {}
    pointers = ref.symbol("gObjectEventGraphicsInfoPointers")
    for i in range(ref.size(ref.at["gObjectEventGraphicsInfoPointers"]) // 4):
        n, at = name("gfx", i), r.ptr_at(pointers + 4 * i)
        info = shows.get(n or "")
        block = info and re.search(rf"{info} = \{{.*?\n\}};", infos, re.S)
        if at is None or not block or n in done:
            continue
        done[n] = i
        field = lambda k: (re.search(rf"\.{k} = (\w+)", block[0]) or [None, None])[1]
        w, h, images = r.u16(at + 8), r.u16(at + 10), r.ptr_at(at + 28)
        size = w * h // 2
        if images is None:
            continue
        table = tables.get(field("images"))
        if (str(w), str(h)) != (field("width"), field("height")) or table is None:
            rep["left"].append(f"{n}: Ruby's is {w} by {h}, the engine's {field('width')} by {field('height')}")
            continue
        frames = []
        home = ref.size(images) // 8 if images in ref.names else 40
        while len(frames) < min(home, 64) and (a := r.ptr_at(images + 8 * len(frames))) is not None and r.u16(images + 8 * len(frames) + 4) == size:
            frames.append(a)
        if isinstance(table, str):
            table = [(table, k) for k in range(len(frames))]
        if len(frames) != len(table):
            rep["left"].append(f"{n}: {len(frames)} frames, the engine has {len(table)}")
            continue
        touched = False
        for (pic, k), a in zip(table, frames):
            for rel in pics.get(pic, []):
                sh = sheets.get(rel) or sheets.setdefault(rel, Sheet(tree, rel, w // 8, h // 8))
                if k < sh.count:
                    touched |= sh.put(k, r.raw(a, size))
                    break
                k -= sh.count
        tag = tag_name.get(r.u16(at + 2))
        if tag and tag != field("paletteTag") and field("paletteTag") in tags:
            new = re.sub(r"\.paletteTag = \w+", f".paletteTag = {tag}", block[0], count=1)
            infos = infos.replace(block[0], new)
            touched = True
        if touched:
            _diff(rep, "people and things", n)
    pal_files = dict(re.findall(r"(gObjectEventPal_\w+)\[\]\s*=\s*INC\w+\(\"(graphics/[^\"]+)\.(?:pal|gbapal)\"", (tree / OBJ / "object_event_graphics.h").read_text()))
    uses = {t: p for p, t in re.findall(r"\{(gObjectEventPal_\w+),\s*(OBJ_EVENT_PAL_TAG_\w+)\}", (tree / "src/event_object_movement.c").read_text())}
    at = ref.symbol("sObjectEventSpritePalettes")
    for i in range(64):
        p, tag = r.ptr_at(at + 8 * i), r.u16(at + 8 * i + 4)
        if p is None or tag == 0x11FF:
            break
        f = pal_files.get(uses.get(tag_name.get(tag, ""), ""))
        f = f and tree / (f + ".pal")
        if f and f.is_file() and jasc_to_gba_pal(f.read_text())[2:] != (now := r.raw(p, 32))[2:]:
            _diff(rep, "colours", tag_name[tag])
            if not dry:
                f.write_text(gba_pal_to_jasc(now), newline="")
    if not dry:
        for sh in sheets.values():
            if sh.changed:
                sh.f.write_bytes(tiles_to_png(bytes(sh.tiles), None, sh.cols))
        if infos != info_text:
            info_file.write_text(infos)
    return _finish(rep)


def trainers(ref: Ref, tree: Path, dry: bool = False) -> dict:
    """The pictures of trainers in battle, front and back."""
    tree, r, rep = Path(tree), ref.hack, {}
    t = (tree / "src/data/graphics/trainers.h").read_text()
    files = dict(re.findall(r"(gTrainer\w+)\[\]\s*=\s*INC\w+\(\"(graphics/trainers/[^\"]+)\"", t))
    def write(n: str, side: str, tiles: bytes, colours: bytes) -> None:
        m = re.search(rf"\[{n}\] =\s*\{{.*?\.{side}Pic = \w+\((?:\d+, )?(\w+), (\w+)", t, re.S)
        pic, pal = (files.get(x) for x in m.groups()) if m else (None, None)
        if not pic or not pal or not (tree / pic).is_file():
            rep.setdefault("not_in_tree", []).append(f"{n} ({side})")
            return
        old = png_to_tiles((tree / pic).read_bytes())
        if len(old) != len(tiles):
            rep.setdefault("issues", []).append(f"{n} ({side}): {len(tiles) // 32} tiles, the engine's has {len(old) // 32}")
            return
        was = jasc_to_gba_pal((tree / pal).read_text()) if pal.endswith(".pal") else _colours((tree / pal).read_bytes())
        if old != tiles or was[2:] != colours[2:32]:
            _diff(rep, side, n)
            if not dry:
                (tree / pic).write_bytes(tiles_to_png(tiles, colours[:32], 8))
                if pal.endswith(".pal"):
                    (tree / pal).write_text(gba_pal_to_jasc(colours[:32]), newline="")
                elif pal != pic:
                    (tree / pal).write_bytes(tiles_to_png(png_to_tiles((tree / pal).read_bytes()), colours[:32], read_png((tree / pal).read_bytes())[0] // 8))
    done = set()
    a, b = ref.symbol("gTrainerFrontPicTable"), ref.symbol("gTrainerFrontPicPaletteTable")
    for i in range(FRONT_PICS):
        n = name("pic", i)
        if not n or n in done or i in (9, 69) and ref.full:              # two of Ruby's that nobody uses
            continue
        done.add(n)
        try:
            write(n, "front", ri.lz77_decompress(r.data, r.ptr_at(a + 8 * i)), ri.lz77_decompress(r.data, r.ptr_at(b + 8 * i)))
        except (ValueError, IndexError, TypeError, struct.error) as e:
            rep.setdefault("issues", []).append(f"{n}: {e}")
    a, b = ref.symbol("gTrainerBackPicTable"), ref.symbol("gTrainerBackPicPaletteTable")
    for i, n in enumerate(BACK_PICS):
        p, c = r.ptr_at(a + 8 * i), r.ptr_at(b + 8 * i)
        if p is not None and c is not None:
            try:
                write(n, "back", ri.lz77_decompress(r.data, p), ri.lz77_decompress(r.data, c))
            except (ValueError, IndexError, struct.error) as e:
                rep.setdefault("issues", []).append(f"{n}: {e}")
    return _finish(rep)


def windows(ref: Ref, tree: Path, dry: bool = False) -> dict:
    """The message box (Ruby's is blue) and the frames to choose from in the options."""
    tree, r, rep, d = Path(tree), ref.hack, {}, Path(tree) / "graphics/text_window"
    def put(f: Path, tiles: bytes, colours: bytes, what: str) -> None:
        old = f.read_bytes()
        if png_to_tiles(old) != tiles or _colours(old)[2:] != colours[2:]:
            _diff(rep, "window frames", what)
            if not dry:
                f.write_bytes(tiles_to_png(tiles, colours, read_png(old)[0] // 8))
    f = d / "message_box.png"
    was, blue = _colours(f.read_bytes()), r.raw(ref.symbol("gFontDefaultPalette"), 32)
    put(f, r.raw(ref.symbol("gDialogueFrame_Gfx"), 32 * 14), was[:22] + blue[22:30] + was[30:], "message box")
    for n in range(1, 21):
        put(d / f"{n}.png", r.raw(ref.symbol(f"gTextWindowFrame{n}_Gfx"), 32 * 9), r.raw(ref.symbol(f"gTextWindowFrame{n}_Pal"), 32), str(n))
    return _finish(rep)


BIRCH = {"Welcome": "Welcome", "ThisIsPokemon": "Pokemon", "WorldInhabitedByPokemon": "MainSpeech", "AndYouAre": "AndYouAre", "AreYouBoyOrGirl": "BoyOrGirl", "WhatsYourName": "WhatsYourName",
         "SoItsPlayer": "SoItsPlayer", "AhOkayYouArePlayer": "YourePlayer", "AreYouReady": "AreYouReady"}


def birch(ref: Ref, tree: Path, dry: bool = False) -> dict:
    """What Professor Birch says at the start, the Pokemon he shows and the colours behind him."""
    from . import text as textmod
    tree, r, rep = Path(tree), ref.hack, {}
    f = tree / "data/text/birch_speech.inc"
    t = f.read_text()
    for mine, theirs in BIRCH.items():
        at = ref.symbol("gBirchSpeech_" + mine)
        end = r.data.find(b"\xff", at, at + 1500)
        m = re.search(rf"^gText_Birch_{theirs}::\n((?:\t\.string [^\n]*\n)+)", t, re.M)
        if end < 0 or not m:
            continue
        said, bad = textmod.to_source(r.data[at:end + 1])
        old = "".join(re.findall(r'"(.*)"', m[1])).removesuffix("$")
        tail = re.search(r"(?:\\p|\\n|\\l)*$", old)[0]
        said = re.sub(r"(?:\\p|\\n|\\l)*$", "", said)
        if bad or '"' in said or said == old.removesuffix(tail):
            continue
        parts = [p for p in re.split(r"(?<=\\n)|(?<=\\l)|(?<=\\p)", said + tail) if p] or [""]
        _diff(rep, "introduction", theirs)
        t = t[:m.start(1)] + "".join(f'\t.string "{p}"\n' for p in parts) + '\t.string "$"\n' + t[m.end(1):]
    pals = {"bg0": ref.symbol("gUnknown_081E764C"), "bg1": ref.symbol("gUnknown_081E764C") + 32, "bg2": ref.symbol("gUnknown_081E795C")}
    for n, at in pals.items():
        g = tree / f"graphics/birch_speech/{n}.pal"
        if jasc_to_gba_pal(g.read_text()) != r.raw(at, 32):
            _diff(rep, "introduction", n)
            if not dry:
                g.write_text(gba_pal_to_jasc(r.raw(at, 32)), newline="")
    table = ref.at["gMonFrontPicTable"]
    azurill = next(o for o in range(ref.at["CB2_InitMainMenu"] & ~3, ref.at["CB2_InitMainMenu"] + 0x4000, 4) if ref.base.u32(o) == 0x08000000 + table + 8 * 350)
    who = name("species", (r.u32(azurill) - 0x08000000 - ref.symbol("gMonFrontPicTable")) // 8 & 0xFFFF)
    if who:
        _diff(rep, "introduction", who)
        g = tree / "src/main_menu.c"
        if not dry:
            f.write_text(t)
            g.write_text(g.read_text().replace("SPECIES_LOTAD", who))
    return _finish(rep)
