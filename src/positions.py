"""
positions.py — Remembers the positions of the faders/knobs (absolute controls).

The K3 can't report its positions at startup (a firmware limitation), so the bridge REMEMBERS the
last value it saw from each control and restores it in Rekordbox when it starts. They're saved in a
simple JSON file. Key = "function|deck", value = 0-127.
"""
from __future__ import annotations

import json
from pathlib import Path


def load_positions(path) -> dict:
    """Read the file and return {(function, deck): value}. {} if it's missing or broken."""
    p = Path(path)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {}
    out: dict = {}
    for key, value in data.items():
        try:
            func, deck = key.rsplit("|", 1)
            out[(func, int(deck))] = int(value)
        except (ValueError, TypeError):
            continue
    return out


def save_positions(path, positions: dict) -> None:
    """Save {(function, deck): value} as JSON {"function|deck": value}."""
    data = {f"{func}|{deck}": int(value) for (func, deck), value in positions.items()}
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
