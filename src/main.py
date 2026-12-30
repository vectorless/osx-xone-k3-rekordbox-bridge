"""
main.py — Entry point of the bridge:  K3  <->  "PIONEER DDJ-SX" virtual port  <->  Rekordbox

The full flow goes both ways:
  - CONTROLS: K3 (in) -> translate -> virtual port -> Rekordbox.
  - LEDs:     Rekordbox -> virtual port -> translate back -> K3 (out) -> they light up.

We CREATE the virtual port ourselves with CoreMIDI (see coremidi_port.py), so the bridge IS the
device and there's no feedback loop.

IMPORTANT: Rekordbox can also read the K3 directly. If you ever made a MIDI mapping for the K3 in
Rekordbox, delete it, or every press will register twice.

Usage:
    python src/main.py --dry-run     # translate and print, without the virtual port or LEDs
    python src/main.py               # full bridge + LEDs
    python src/main.py --verbose     # also log every message (debugging ONLY: adds latency)
    python src/main.py --in XONE
    python src/main.py --no-leds     # without LED feedback
    python src/main.py --list        # list the ports and exit
"""
from __future__ import annotations

import argparse
import sys
import threading
import time

import mido

from midi_router import MidiRouter, load_yaml, INPUT_CFG, TARGET_CFG, ROOT
from coremidi_port import VirtualMidiPort
from positions import load_positions, save_positions

STATE_FILE = ROOT / "state" / "positions.json"

# Lock for writing to the K3's output from two places without clashing: the feedback thread
# (Rekordbox's LEDs) and the main thread (EQ kill LEDs).
_led_lock = threading.Lock()


def pick(ports: list[str], preferred: str | None, needles: tuple[str, ...]) -> str | None:
    if preferred:
        for p in ports:
            if preferred.lower() in p.lower():
                return p
        return None
    for needle in needles:
        for p in ports:
            if needle in p.lower():
                return p
    return None


def clear_leds(k3_out, channel: int) -> None:
    """Turn off all the K3's LEDs (note_on with velocity 0 on every note)."""
    for n in range(128):
        k3_out.send(mido.Message("note_on", channel=channel, note=n, velocity=0))


def replay_scheduler(vport: VirtualMidiPort, router: MidiRouter) -> None:
    """Send the fader/EQ positions again several times after Rekordbox connects.
    Rekordbox takes a while to open its MIDI input and set up the mixer, so a single send gets lost.
    Repeating is safe: `replay_positions` sends the CURRENT position (if you move something, it sends
    the new value), so it doesn't fight what you do."""
    for delay in (0.3, 0.7, 1.5, 3.0, 5.0):
        time.sleep(delay)
        for m in router.replay_positions():
            vport.send(bytes(m.bytes()))


def feedback_loop(vport: VirtualMidiPort, router: MidiRouter, k3_out) -> None:
    """Thread: receives Rekordbox's feedback. It's used to (1) light the K3's LEDs and (2) force Master
    Tempo ON at startup. Since the bridge IS the device (not a loopback), there's no loop."""
    parser = mido.Parser()
    enforced: set = set()
    replayed = False
    while True:
        data = vport.get()
        if data is None:      # the port was closed
            return
        if not replayed:      # Rekordbox just connected -> restore the positions (several times)
            replayed = True
            threading.Thread(target=replay_scheduler, args=(vport, router), daemon=True).start()
            print(f"[startup] restoring fader/EQ positions ({len(router.positions)} controls)...")
        parser.feed(data)
        for rb_msg in parser:
            # (1) LEDs: Rekordbox -> K3
            for led in router.translate_feedback(rb_msg):
                if k3_out is not None:
                    with _led_lock:
                        k3_out.send(led)
            # (2) Startup enable: force Master Tempo ON (once, if it's OFF)
            toggle, log = router.feedback_enforce(rb_msg, enforced)
            for m in toggle:
                vport.send(bytes(m.bytes()))
            if log:
                print(log)


def main() -> None:
    ap = argparse.ArgumentParser(description="MIDI bridge: Xone K3 <-> virtual Pioneer DDJ <-> Rekordbox")
    ap.add_argument("--dry-run", action="store_true", help="Translate and print only, no virtual port or LEDs")
    ap.add_argument("--in", dest="in_port", help="Part of the input port's name (K3)")
    ap.add_argument("--no-leds", action="store_true", help="Don't send LED feedback to the K3")
    ap.add_argument("--list", action="store_true", help="List the MIDI ports and exit")
    ap.add_argument("--verbose", "-v", action="store_true",
                    help="Print every translated message (adds latency; for debugging only)")
    args = ap.parse_args()
    # In a dry run the log IS the output, so we always print.
    verbose = args.verbose or args.dry_run

    if args.list:
        print("Inputs :", *(f"\n  - {p}" for p in mido.get_input_names()))
        print("Outputs:", *(f"\n  - {p}" for p in mido.get_output_names()))
        return

    router = MidiRouter(load_yaml(INPUT_CFG), load_yaml(TARGET_CFG))
    router.positions.update(load_positions(STATE_FILE))   # saved values on top of the defaults
    target_name = load_yaml(TARGET_CFG).get("target", {}).get("device_name", "PIONEER DDJ-SX")

    in_name = pick(mido.get_input_names(), args.in_port, ("xone", "k3"))
    if not in_name:
        sys.exit("Couldn't find the K3 among the MIDI inputs. Is it plugged in? (try --list)")
    print(f"Input (K3):         {in_name}")

    vport = None
    k3_out = None
    if args.dry_run:
        print("Output:             --dry-run (no virtual port or LEDs)")
    else:
        vport = VirtualMidiPort(target_name)
        print(f"Output (virtual):   {target_name}  (CoreMIDI, no loop)")
        if not args.no_leds:
            out_name = pick(mido.get_output_names(), None, ("xone", "k3"))
            if out_name:
                k3_out = mido.open_output(out_name)
                clear_leds(k3_out, router.k3_channel)
                print(f"LEDs (K3 out):      {out_name}")

                # LED sender for EQ kill (turns the button's LED on/off; the lock makes it thread-safe).
                def _led_sender(note, on, _out=k3_out, _ch=router.k3_channel):
                    with _led_lock:
                        _out.send(mido.Message("note_on", channel=_ch, note=note, velocity=127 if on else 0))
                router.led_sender = _led_sender
            else:
                print("LEDs:               (couldn't find the K3's output; no LEDs)")
        threading.Thread(target=feedback_loop, args=(vport, router, k3_out), daemon=True).start()

    hint = "" if verbose else "  (--verbose to see every message)"
    print(f"\nBridge running. Move the K3's controls. Ctrl+C to quit.{hint}\n")

    def handle(msg) -> None:
        """Translate one K3 message and send it to Rekordbox."""
        # NOTE: nothing is printed per message unless you use --verbose: printing to the console
        # delays the messages that follow -> laggy knobs.
        outs = router.translate(msg)
        for o in outs:
            if vport:
                vport.send(bytes(o.bytes()))
            if verbose:
                print(f"  K3 {msg.type:<13} -> {o}")
        if verbose and not outs and msg.type in ("control_change", "note_on", "note_off"):
            print(f"  K3 {msg.type:<13} (not mapped) {msg}")

    # macOS can slow down the timers of a program in the background, and that's where the bridge is
    # while you use Rekordbox. In a simulation of that, polling went from ~2 ms to ~55 ms of delay.
    # So we use a callback: CoreMIDI calls us as soon as each message arrives, without timers.
    with mido.open_input(in_name, callback=handle) as inport:
        try:
            while True:
                time.sleep(1)   # `handle` does the work; here we only wait for Ctrl+C
        except KeyboardInterrupt:
            print("\nBye.")
        finally:
            inport.callback = None   # no new messages while we close
            if not args.dry_run:
                save_positions(STATE_FILE, router.positions)   # remember the positions for next time
                print("Positions saved.")
            if k3_out is not None:
                clear_leds(k3_out, router.k3_channel)
                k3_out.close()
            if vport:
                vport.close()


if __name__ == "__main__":
    if getattr(sys, "frozen", False):
        # A double click opens it in Terminal, which may close the window on exit: we pause so the
        # error can be read (e.g. "Couldn't find the K3").
        try:
            main()
        except SystemExit as e:
            if e.code not in (None, 0):
                print(e.code if isinstance(e.code, str) else f"Exited with code {e.code}")
                input("\nPress Enter to close...")
                raise SystemExit(1)
            raise
        except Exception:
            import traceback
            traceback.print_exc()
            input("\nPress Enter to close...")
            raise SystemExit(1)
    else:
        main()
