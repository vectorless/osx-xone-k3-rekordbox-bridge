"""
test_led.py — Discover how the Xone K3's LEDs work.

The K3 lights its LEDs when it receives note_on on its INPUT port (for us, the "XONE:K3" OUTPUT). On
the K3 (as on the K2) the COLOUR depends on WHICH NOTE you send: each button answers to ~3 notes = 3
colours (offset +36), set in the Xone Controller Editor. velocity>0 turns it on, velocity 0 off.

Usage:
    python src/test_led.py --note 24            # lights ONLY note 24 and keeps it on
    python src/test_led.py --note 60            # 24+36 -> same button, another colour?
    python src/test_led.py                      # sweeps notes 0-127, one at a time (find them all)
    python src/test_led.py --from 20 --to 60
    python src/test_led.py --channel 15         # 1-based channel (the K3 sends/receives on 15)
"""
from __future__ import annotations

import argparse
import sys
import time

import mido


def pick_out(preferred: str | None) -> str:
    ports = mido.get_output_names()
    needles = (preferred.lower(),) if preferred else ("xone", "k3")
    for n in needles:
        for p in ports:
            if n in p.lower():
                return p
    sys.exit("Couldn't find the K3 among the MIDI outputs:\n  " + "\n  ".join(ports))


def all_off(out, ch: int) -> None:
    for n in range(128):
        out.send(mido.Message("note_on", channel=ch, note=n, velocity=0))


def main() -> None:
    ap = argparse.ArgumentParser(description="Xone K3 LED finder")
    ap.add_argument("--out", help="Part of the K3's output port name")
    ap.add_argument("--channel", type=int, default=15, help="MIDI channel, 1-based (K3 = 15)")
    ap.add_argument("--note", type=int, help="Light ONLY this note and keep it on")
    ap.add_argument("--vel", type=int, default=127, help="Velocity to send (default 127)")
    ap.add_argument("--from", dest="lo", type=int, default=0, help="First note of the sweep")
    ap.add_argument("--to", dest="hi", type=int, default=127, help="Last note of the sweep")
    ap.add_argument("--delay", type=float, default=0.35, help="Seconds per note in the sweep")
    args = ap.parse_args()

    ch = args.channel - 1
    name = pick_out(args.out)
    print(f"Output: {name}   channel {args.channel} (0-based {ch})\n")

    with mido.open_output(name) as out:
        try:
            if args.note is not None:
                out.send(mido.Message("note_on", channel=ch, note=args.note, velocity=args.vel))
                print(f"Note {args.note} (vel {args.vel}) ON. Which LED lit up, and in what colour?")
                print("Ctrl+C to turn it off and quit.")
                while True:
                    time.sleep(1)
            else:
                print("Sweeping notes. Write down which LED lights up for each number.\n")
                for n in range(args.lo, args.hi + 1):
                    out.send(mido.Message("note_on", channel=ch, note=n, velocity=args.vel))
                    print(f"  note {n:>3} ON")
                    time.sleep(args.delay)
                    out.send(mido.Message("note_on", channel=ch, note=n, velocity=0))
        except KeyboardInterrupt:
            pass
        finally:
            all_off(out, ch)
            print("\nAll LEDs off. Bye.")


if __name__ == "__main__":
    main()
