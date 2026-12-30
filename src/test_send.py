"""
test_send.py — RECEPTION test. Sends known DDJ-SX messages to Rekordbox, WITHOUT the K3, to find out
whether Rekordbox receives our MIDI and reacts to it.

With Rekordbox open (MIXER view on) and this script running, watch Deck 1:

    python src/test_send.py            # sweeps Deck 1's volume fader (CC 0x13) in a loop
    python src/test_send.py --play     # toggles Deck 1's Play/Pause every 2 s (load a track)
    python src/test_send.py --deck 2   # tries another deck

This script creates the virtual "PIONEER DDJ-SX" itself: run it with the bridge STOPPED and BEFORE
opening Rekordbox (it looks for controllers when it starts).

Reading the result:
  - The fader/play on screen MOVES -> Rekordbox receives. The problem is earlier (K3/translation).
  - NOTHING moves -> Rekordbox doesn't receive. The problem is the virtual port or Rekordbox.
"""
from __future__ import annotations

import argparse
import sys
import time

import mido


VIRTUAL_NAME = "PIONEER DDJ-SX"   # the same as device_name in config/rekordbox_target.yaml


def main() -> None:
    ap = argparse.ArgumentParser(description="Diagnostic: sends DDJ-SX MIDI to Rekordbox")
    ap.add_argument("--play", action="store_true", help="Toggle Play/Pause instead of sweeping the fader")
    ap.add_argument("--deck", type=int, default=1, help="Deck 1-4")
    args = ap.parse_args()

    ch = args.deck - 1  # deck 1..4 -> channel 0..3
    if VIRTUAL_NAME in mido.get_input_names():
        sys.exit(f"A '{VIRTUAL_NAME}' port already exists. Stop the bridge (Ctrl+C) and try again.")
    port = mido.open_ioport(VIRTUAL_NAME, virtual=True)
    print(f"Output: {VIRTUAL_NAME}   (Deck {args.deck} -> MIDI channel {ch})")
    print("Watch Rekordbox. Ctrl+C to quit.\n")

    with port as out:
        try:
            if args.play:
                while True:
                    out.send(mido.Message("note_on", channel=ch, note=11, velocity=127))
                    out.send(mido.Message("note_off", channel=ch, note=11, velocity=0))
                    print("Play/Pause -> toggle (note 0x0B)")
                    time.sleep(2)
            else:
                # 14-bit HiRes: MSB on CC 19 (0x13) + LSB on CC 51 (0x33).
                sweep = list(range(0, 128, 2)) + list(range(126, -1, -2))
                while True:
                    for v in sweep:
                        v14 = round(v / 127 * 16383)
                        out.send(mido.Message("control_change", channel=ch, control=19, value=(v14 >> 7) & 0x7F))
                        out.send(mido.Message("control_change", channel=ch, control=51, value=v14 & 0x7F))
                        print(f"fader Deck {args.deck} -> {v:>3}  (HiRes CC 0x13+0x33)", end="\r")
                        time.sleep(0.03)
        except KeyboardInterrupt:
            print("\nBye.")


if __name__ == "__main__":
    main()
