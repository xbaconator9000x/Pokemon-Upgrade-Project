"""Saved upgrade defaults, so the same choices apply to every ROM without retyping options.

The file is JSON (default `~/.config/upc/settings.json`, or `--settings PATH`). Anything given on the command line wins.
Keys: modernise (bool), keep (list of expansion switch names), keep_intro (bool), look (auto or own, words, or expansion: whose menus and wording), shiny_odds (int, of 65536),
keep_cries, keep_all_species, dev (bool), options (what `upc options` lists), set (switches of the engine by name)."""
from __future__ import annotations

import json
import os
from pathlib import Path

DEFAULTS = {
    "modernise": True,
    "keep": [],
    "keep_intro": False,
    "look": "auto",
    "shiny_odds": 16,
    "keep_cries": False,
    "keep_all_species": False,
    "dev": False,
    "options": {},
    "set": {},
}
KNOWN = set(DEFAULTS)


def default_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "upc" / "settings.json"


def load(path: str | Path | None = None) -> dict:
    p = Path(path) if path else default_path()
    out = {k: type(v)(v) if isinstance(v, (list, dict)) else v for k, v in DEFAULTS.items()}
    if p.is_file():
        data = json.loads(p.read_text())
        bad = sorted(set(data) - KNOWN)
        if bad:
            raise ValueError(f"unknown setting(s) in {p}: {', '.join(bad)}")
        out.update(data)
    if out["look"] not in ("auto", "own", "words", "expansion"):
        raise ValueError(f"look in {p} must be own (or auto), words or expansion")
    out["keep"] = list(out["keep"])
    out["shiny_odds"] = int(out["shiny_odds"])
    return out


def save(values: dict, path: str | Path | None = None) -> Path:
    p = Path(path) if path else default_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    clean = {k: values[k] for k in DEFAULTS if k in values}
    p.write_text(json.dumps(clean, indent=2, sort_keys=True) + "\n")
    return p


def apply_to_port_args(a, s: dict) -> None:
    """Fill port options the command line left at their defaults from the saved settings."""
    if not getattr(a, "modernise", False) and s["modernise"]:
        a.modernise = True
    a.keep = sorted(set(list(getattr(a, "keep", None) or []) + s["keep"]))
    for k in ("keep_intro", "keep_cries", "keep_all_species", "dev"):
        if s[k] and not getattr(a, k, False):
            setattr(a, k, True)
    if s["look"] != "auto" and getattr(a, "look", "auto") == "auto":
        a.look = s["look"]
    if getattr(a, "shiny_odds", 16) == 16 and s["shiny_odds"] != 16:
        a.shiny_odds = s["shiny_odds"]
