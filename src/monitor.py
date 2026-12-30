"""
monitor.py — Listen to the Xone K3 and print its MIDI messages.

What it's for: checking that we read the K3 correctly and LEARNING which CC/Note each control sends.
It looks up each message in config/xone_k3_input.yaml to label it in plain words
("I moved column 1's fader" -> CC 16).

Usage:
    python src/monitor.py --list           # list the MIDI input ports and exit
    python src/monitor.py                   # find the K3 and listen
    python src/monitor.py --port "XONE"     # choose a port by part of its name
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    import mido
except ImportError:
    sys.exit("'mido' is missing. Install the dependencies: pip install -r requirements.txt")

try:
    import yaml
except ImportError:
    yaml = None

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "xone_k3_input.yaml"


def load_lookup(config_path: Path) -> dict:
    """dict {(type, number): (label, column)} from the input YAML."""
    if yaml is None or not config_path.exists():
        return {}
    data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    lookup: dict = {}
    for ctrl in (data.get("controls") or {}).values():
        label = ctrl.get("label", "?")
        for col, num in enumerate(ctrl.get("cc", []), start=1):
            lookup[("cc", num)] = (label, col)
        for col, num in enumerate(ctrl.get("note", []), start=1):
            lookup[("note", num)] = (label, col)
    return lookup


def annotate(msg, lookup: dict) -> str:
    if msg.type == "control_change":
        key = ("cc", msg.control)
    elif msg.type in ("note_on", "note_off"):
        key = ("note", msg.note)
    else:
        return ""
    label, col = lookup.get(key, ("", None))
    return f"{label}  [Col {col}]" if col else ""


def pick_port(preferred: str | None) -> str:
    ports = mido.get_input_names()
    if not ports:
        sys.exit("No MIDI input ports found. Is the K3 plugged in?")
    if preferred:
        for p in ports:
            if preferred.lower() in p.lower():
                return p
        sys.exit(f"No port matches '{preferred}'. Available:\n  " + "\n  ".join(ports))
    for needle in ("xone", "k3"):
        for p in ports:
            if needle in p.lower():
                return p
    if len(ports) == 1:
        return ports[0]
    sys.exit("Couldn't detect the K3. Use --port <part of its name>. Ports:\n  " + "\n  ".join(ports))


def main() -> None:
    ap = argparse.ArgumentParser(description="Xone K3 MIDI monitor")
    ap.add_argument("--list", action="store_true", help="List the input ports and exit")
    ap.add_argument("--port", help="Part of the name of the port to open")
    args = ap.parse_args()

    if args.list:
        print("MIDI input ports:")
        for p in mido.get_input_names():
            print(f"  - {p}")
        return

    lookup = load_lookup(CONFIG_PATH)
    if not lookup:
        print("(warning) Couldn't load the mapping YAML; showing raw messages without labels.\n")

    port_name = pick_port(args.port)
    print(f"Listening to: {port_name}")
    print("Move the K3's controls. Ctrl+C to quit.\n")
    print(f"{'ch':>2}  {'type':<14} {'num':>3} {'val':>3}  control")
    print("-" * 52)

    with mido.open_input(port_name) as inport:
        try:
            for msg in inport:
                ch = getattr(msg, "channel", None)
                ch_s = str(ch + 1) if ch is not None else "-"   # 1-based, easier to read
                if msg.type == "control_change":
                    num, val = msg.control, msg.value
                elif msg.type in ("note_on", "note_off"):
                    num, val = msg.note, msg.velocity
                else:
                    num, val = "", ""
                print(f"{ch_s:>2}  {msg.type:<14} {str(num):>3} {str(val):>3}  {annotate(msg, lookup)}")
        except KeyboardInterrupt:
            print("\nBye.")


if __name__ == "__main__":
    main()
