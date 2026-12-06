"""Take what the hack replaced out of the build.

The expansion links every song, voicegroup and sample in its tree whether or not anything uses it. An export that points a
song slot at the hack's own copy leaves the expansion's song, and the voicegroups and samples only that song used, linked
for nothing. This works out what is still reachable and removes the rest, so a hack that replaces much of the music gets
that room back.

Reachability, by name:
  songs       a song_table.inc entry keeps its song (.mid and midi.cfg line); a .mid nothing in the table names goes
  voicegroups kept when a kept song (its -G flag in midi.cfg), a kept voicegroup, or any file outside sound/ names it
  samples     kept when a kept voicegroup, the generated music, or any file outside the sound data names it
A song with no -G flag uses mid2agb's default, voicegroup_dummy."""
from __future__ import annotations

import re
from pathlib import Path

TOKEN = re.compile(r"\b(?:voicegroup_\w+|DirectSoundWaveData_\w+|ProgrammableWaveData_\w+|keysplit_\w+)\b")
GEN = ("data/upc_music.s", "data/upc_cries.s")


def _read(p: Path) -> str:
    return p.read_text(errors="ignore") if p.exists() else ""


def _outside_tokens(tree: Path, skip: set[Path]) -> set[str]:
    """Names that code or data outside the sound folders refer to: these must stay."""
    out: set[str] = set()
    for sub in ("src", "include", "data", "asm"):
        for p in (tree / sub).rglob("*"):
            if p.is_file() and p.suffix in (".c", ".h", ".s", ".inc", ".json", ".txt") and p not in skip:
                out.update(TOKEN.findall(_read(p)))
    for f in ("sound/cry_tables.inc", "sound/music_player_table.inc", "sound/MPlayDef.s", "sound/keysplit_tables.inc"):
        out.update(TOKEN.findall(_read(tree / f)))
    return out


def plan(tree: Path) -> dict:
    tree = Path(tree)
    midi = tree / "sound/songs/midi"
    table = _read(tree / "sound/song_table.inc")
    kept_songs = set(re.findall(r"^\s*song\s+(\w+)\s*,", table, re.M))
    cfg = {}
    for line in _read(midi / "midi.cfg").splitlines():
        m = re.match(r"(\S+)\.mid:\s*(.*)", line)
        if m:
            cfg[m[1]] = m[2]
    mids = sorted(p.stem for p in midi.glob("*.mid"))
    gone_songs = [s for s in mids if s not in kept_songs]
    groups_of_kept, unknown = set(), False  # `unknown` stays for a reader that cannot tell; none today
    for s in mids:
        if s in kept_songs:
            g = re.search(r"-G(\S*)", cfg.get(s, ""))
            groups_of_kept.add("voicegroup" + g[1] if g else "voicegroup_dummy")  # mid2agb's default
    vgdir = tree / "sound/voicegroups"
    vg_text, vg_file = {}, {}
    for p in vgdir.rglob("*.inc"):
        t = _read(p)
        for name in re.findall(r"^voice_group\s+(\w+)", t, re.M):
            vg_text[f"voicegroup_{name}" if not name.startswith("voicegroup") else name] = t
            vg_file[f"voicegroup_{name}" if not name.startswith("voicegroup") else name] = p
    # voicegroups in the same file as a kept one stay (a file can hold several)
    outside = _outside_tokens(tree, set())
    gen = "".join(_read(tree / g) for g in GEN)
    gen_tokens = set(TOKEN.findall(gen))
    roots = {v for v in groups_of_kept} | {t for t in outside | gen_tokens if t.startswith("voicegroup_")}
    keep_vg: set[str] = set()
    todo = [r for r in roots if r in vg_text]
    while todo:
        v = todo.pop()
        if v in keep_vg:
            continue
        keep_vg.add(v)
        todo += [t for t in TOKEN.findall(vg_text.get(v, "")) if t.startswith("voicegroup_") and t in vg_text]
    if unknown:
        keep_vg = set(vg_text)
    keep_files = {vg_file[v] for v in keep_vg}
    drop_files = sorted({p for p in vg_file.values() if p not in keep_files})
    live_text = "".join(_read(p) for p in keep_files) + gen
    keep_samples = set(TOKEN.findall(live_text)) | {t for t in outside if t.startswith(("DirectSound", "Programmable"))}
    return {"songs": gone_songs, "voicegroup_files": drop_files, "keep_samples": keep_samples, "unknown_group": unknown,
            "kept_songs": len(kept_songs)}


_BLOCK = r'(?:\t\.align 2\n)?{lab}::\n(?:\.if[^\n]*\n)?\t\.incbin "([^"]+)"\n(?:\.endif\n)?\n?'


def apply(tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    p = plan(tree)
    rep = {"songs_removed": len(p["songs"]), "voicegroup_files_removed": len(p["voicegroup_files"]), "samples_removed": 0,
           "bytes_freed": 0, "kept_all_voicegroups": p["unknown_group"]}
    data = tree / "sound/direct_sound_data.inc"
    text = _read(data)
    freed = 0
    for lab, f in re.findall(r'^(DirectSoundWaveData_\w+)::\n(?:\.if[^\n]*\n)?\t\.incbin "([^"]+)"', text, re.M):
        if lab in p["keep_samples"]:
            continue
        rep["samples_removed"] += 1
        b = tree / f
        freed += b.stat().st_size if b.exists() else 0
        text = re.sub(_BLOCK.format(lab=re.escape(lab)), "", text, count=1)
    rep["bytes_freed"] = freed
    for s in p["songs"]:
        mid = tree / "sound/songs/midi" / f"{s}.mid"
        freed_song = len(mid.read_bytes()) if mid.exists() else 0
        rep["bytes_freed"] += freed_song
    if dry_run:
        return rep
    data.write_text(text)
    cfg = tree / "sound/songs/midi/midi.cfg"
    ct = _read(cfg)
    for s in p["songs"]:
        (tree / "sound/songs/midi" / f"{s}.mid").unlink(missing_ok=True)
        (tree / "sound/songs/midi" / f"{s}.s").unlink(missing_ok=True)
        ct = re.sub(rf"^{re.escape(s)}\.mid:.*\n", "", ct, flags=re.M)
    cfg.write_text(ct)
    vgl = tree / "sound/voice_groups.inc"
    t = _read(vgl)
    for f in p["voicegroup_files"]:
        rel = f.relative_to(tree).as_posix()
        t = re.sub(rf'^\.include "{re.escape(rel)}"[^\n]*\n', "", t, flags=re.M)
    vgl.write_text(t)
    return rep
