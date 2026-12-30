# XoneK3 → Rekordbox MIDI Bridge (macOS)

A Python MIDI bridge that lets an **Allen & Heath Xone:K3** control **Rekordbox** with the
depth of an official Pioneer controller — LEDs, loops, EQ, and all — by presenting itself to
Rekordbox as a **Pioneer DDJ-SX**.

> ⚠️ **Still being tested** with a real K3 and Rekordbox 7.3.0 (see
> [Limitations](#limitations--notes)) · Not affiliated with AlphaTheta / Pioneer DJ or Allen &
> Heath. Educational / personal project.
>
> Mac version of [FedericoRatcliffe/xone-k3-rekordbox-bridge](https://github.com/FedericoRatcliffe/xone-k3-rekordbox-bridge).

---

## What is this?

Rekordbox reserves its richest features (native jog behaviour, proper LED feedback, deck
controls, etc.) for officially supported Pioneer / AlphaTheta hardware. Third‑party
controllers are limited to basic "MIDI Learn".

This project gets around that: it creates a **virtual MIDI device with the name of a supported
Pioneer controller** (`PIONEER DDJ-SX`). Rekordbox recognises it by name and loads that controller's
**full native profile**. In the middle sits a Python script that:

1. Reads the real MIDI messages coming from your Xone:K3.
2. Translates / enriches them with custom logic.
3. Forwards them to the virtual "Pioneer" device that Rekordbox is listening to.
4. Reads the LED feedback coming back from Rekordbox and lights up the K3.

The mapping lives in editable YAML files, versioned in Git — not trapped inside Rekordbox's
database.

## Why does this exist?

The Xone:K3 was released in **October 2025** — it's brand new, the successor to the legendary
K2. Rekordbox has **no native support** for it, and Rekordbox reserves its best behaviour
(reliable LED feedback, native deck control, advanced features) for officially supported
Pioneer / AlphaTheta hardware. A third‑party controller like the K3 is stuck with basic
**MIDI Learn**: flaky or no LED feedback, restricted control, and a mapping locked inside
Rekordbox's database instead of living in versionable files.

And you can't just hand Rekordbox a mapping file either: it **validates** its device mapping
files (`.midi` / CSV) beyond their format, so hand‑made mappings — even ones dressed up to
look like an official device — get rejected.

So this project flips the approach. Instead of trying to make Rekordbox accept the K3, it
makes the K3 **present itself as hardware Rekordbox already fully supports** — a Pioneer
DDJ‑SX — and does the translation in the middle. That unlocks the complete native profile (LEDs,
loops, 4‑deck control) for a controller Rekordbox would otherwise cripple.

## How it works

```
   Xone:K3 (real)                Python bridge                 Rekordbox
  ┌─────────────┐   MIDI in   ┌────────────────────┐  virtual  ┌──────────────┐
  │  faders,    │ ──────────► │  midi_router.py    │   MIDI    │  sees a real │
  │  EQ, pads,  │             │  translate K3↔DDJ  │ ────────► │  DDJ-SX and  │
  │  encoders   │ ◄────────── │  (virtual port)    │ ◄──────── │  loads its   │
  └─────────────┘  LED feed   └────────────────────┘  feedback │  native map  │
                                                               └──────────────┘
```

The virtual port is created with **CoreMIDI**, which is built into macOS, so the bridge *is* the
device. That's important: a plain loopback port (like the IAC Driver) would echo Rekordbox's own
LED feedback back into Rekordbox, causing phantom plays / cues. Here the feedback comes to us
instead — no loop.

## Features

- ✅ Full deck control on 4 decks: Play/Pause, Cue, Sync, EQ (hi/mid/low), volume faders,
  loops (auto‑loop on/off + size half/double).
- ✅ **Library browsing & preview**: browse with the scroll encoder, enter/exit folders, **load
  to any deck** (SHIFT + that deck's encoder push), and **scrub/seek** the cued track for
  previewing (SHIFT + that deck's encoder turn).
- ✅ **Headphone cue** per deck (grid row 1), with LED.
- ✅ **EQ kill** per band per deck: a button by each EQ knob toggles that band off/on (software
  kill that restores to the knob's real position), with LED indication of the killed state.
- ✅ **Layer 2 = FX**: flip the K3 to Layer 2 (Latching Layers) for effects — a **per‑channel
  filter** (Sound Color FX) on the top knobs, **both Beat FX units** (select, depth, beat/time,
  on/off with LED), and **channel assignment** (SHIFT + encoder cycles the unit through decks
  1→2→3→4, radio‑style).
- ✅ **SHIFT layer**: hold the K3's SHIFT button for alternate functions — the bridge tracks
  SHIFT as internal state (the K3 doesn't change its codes under SHIFT).
- ✅ **Bidirectional LED feedback**: the K3's buttons light up following Rekordbox's real
  state, in the colours you configured in the Xone Controller Editor.
- ✅ **Plug‑and‑play startup**: forces Master Tempo ON across all decks when Rekordbox connects
  (gated by Rekordbox's real state, so it never fights you).
- ✅ **Fader/EQ position memory**: remembers where you left the controls and restores them in
  Rekordbox on restart (the K3 can't report positions by itself — see Limitations).
- ✅ 14‑bit **hi‑res** faders/EQ, clean button "taps", and a clean Ctrl+C shutdown.
- ✅ Mapping in editable **YAML**, versionable in Git.

## Control layout

![Xone:K3 control layout. Layer 1: loops, EQ, volume, headphone cue, sync, cue, play and browsing. Layer 2: Beat FX and filters.](docs/layout.svg)

Each column is one deck. **LAYER** goes 1 → 2 → 3 and back to 1. The bridge doesn't use Layer 3,
so press it twice to get back from Layer 2.

With the K3's factory map, **Play** lights green and **Cue** orange, like on a DDJ-SX, and the other
buttons red. **Play** stays lit while the deck plays and blinks while it's loaded but paused. If you
turn on Latching Layers, which Layer 2 needs, the K3 uses one colour per layer instead: red in Layer 1
(Play and Cue too) and amber in Layer 2. You also have to tell the bridge: see Setup, step 3.

## Requirements

- An **Allen & Heath Xone:K3** configured to match `config/xone_k3_input.yaml` (see Setup).
- **Rekordbox 7** on a paid plan (**Core or higher**, as of December 2026). The DDJ-SX is not
  one of the controllers that unlock PERFORMANCE mode for free.
- **Python 3.9 or newer** (tested with 3.9 and 3.14 on Apple silicon, macOS 27).
- Nothing else: there's no driver to install.

## Setup

1. **Clone this repo**, in Terminal:
   ```bash
   git clone https://github.com/vectorless/osx-xone-k3-rekordbox-bridge.git
   cd osx-xone-k3-rekordbox-bridge
   ```
   If macOS offers to install the *Command Line Tools*, accept, then run the commands again.
   They include Git, Python, and the compiler that Python 3.13 or newer needs for
   `python-rtmidi`.
2. **Create the environment** (only once):
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. **Check your Xone:K3's map.** There's usually nothing to load: with its factory map, the K3
   already sends what the bridge expects (`config/xone_k3_input.yaml`), on **MIDI channel 15**.
   Load **[`hardware/Xone-K3-Factory-Map1.xml`](hardware/Xone-K3-Factory-Map1.xml)** with
   the free *Xone Controller Editor* only if you changed the map, or if you want a different
   colour for each row of buttons (details in **[hardware/README.md](hardware/README.md)**). This is the mapping:

   | Function | Col 1 | Col 2 | Col 3 | Col 4 | Type |
   |---|---|---|---|---|---|
   | Encoder turn (loop size) | CC 0 | CC 1 | CC 2 | CC 3 | Relative |
   | Encoder push (loop on/off) | Note 52 | Note 53 | Note 54 | Note 55 | Trigger |
   | EQ High | CC 4 | CC 5 | CC 6 | CC 7 | Absolute |
   | EQ Mid | CC 8 | CC 9 | CC 10 | CC 11 | Absolute |
   | EQ Low | CC 12 | CC 13 | CC 14 | CC 15 | Absolute |
   | Volume fader | CC 16 | CC 17 | CC 18 | CC 19 | Absolute |
   | Play/Pause | Note 24 | Note 25 | Note 26 | Note 27 | Trigger |
   | Cue | Note 28 | Note 29 | Note 30 | Note 31 | Gate |
   | Sync | Note 32 | Note 33 | Note 34 | Note 35 | Trigger |
   | Headphone cue (grid row 1) | Note 36 | Note 37 | Note 38 | Note 39 | Trigger |
   | EQ High kill | Note 48 | Note 49 | Note 50 | Note 51 | Trigger |
   | EQ Mid kill | Note 44 | Note 45 | Note 46 | Note 47 | Trigger |
   | EQ Low kill | Note 40 | Note 41 | Note 42 | Note 43 | Trigger |

   The EQ‑kill buttons need **LED MODE = REMOTE** in the Xone editor, which is the default (the
   bridge drives their LED to show the killed state). Global controls (not per‑deck): **Scroll turn** → CC 21
   (relative, browse) · **Scroll push** → Note 14 (folder forward/back) · **SHIFT** → Note 15.

   **Layer 2 (FX)** — switch the K3 to Layer 2 with the LAYER button. This needs the K3's
   *Latching Layers* set to *All Controls*, which you do once, on the K3 itself: unplug it, hold
   down the encoder marked **POWER ON SETUP** while you plug it back in, turn it until the second
   button in the grid's top row lights up, press it, turn it until every button is green (the last
   of five options), press it to save, and press **SHIFT** to exit. **LAYER** should now be red. Then
   set `latching_layers: true` in `config/xone_k3_input.yaml` and restart the bridge, or Play and Cue
   won't light up. Layer 2 uses the same physical controls with different codes:

   | Function | Col 1 (FX1) | Col 2 (FX2) | Col 3 | Col 4 | Type |
   |---|---|---|---|---|---|
   | Top knob → per‑channel filter (Sound Color FX) | CC 26 | CC 27 | CC 28 | CC 29 | Absolute |
   | Encoder push → Beat FX select | Note 88 | Note 89 | — | — | Trigger |
   | Encoder turn → Beat FX beat/time | CC 22 | CC 23 | — | — | Relative |
   | 2nd knob → Beat FX depth | CC 30 | CC 31 | — | — | Absolute |
   | 1st button → Beat FX on/off | Note 84 | Note 85 | — | — | Trigger |

   **SHIFT** in Layer 2 is **Note 19**. **SHIFT + encoder turn** (col 1/2) cycles that Beat FX
   unit through decks 1→2→3→4. Set the FX on/off buttons to **LED MODE = REMOTE** for on‑state
   indication. Full detail in **[docs/MIDI_REFERENCE.md](docs/MIDI_REFERENCE.md)**.

   > If you load the file, the K3 remembers it, so you only do it once, from any computer. As of
   > December 2026 Allen & Heath had not yet verified the editor on macOS 27.

4. **Check that the bridge hears the K3**. Run this and move the first fader:
   ```bash
   python src/monitor.py
   ```
   You should see a line like `15  control_change   16 100  Fader (Volume)  [Col 1]`.
   Stop it with **Ctrl+C**.
5. **Only if you ever mapped the K3 in Rekordbox itself**, delete those assignments: in PERFORMANCE
   mode, open **MIDI** (top right) and choose the **XONE:K3** in the device list. Rekordbox
   can read the K3 directly at the same time as the bridge, so every press would register twice.
   A new installation has no assignments.
6. **Run the bridge**:
   ```bash
   python src/main.py
   ```
   This is what a good start looks like:
   ```
   Input (K3):         XONE:K3
   Output (virtual):   PIONEER DDJ-SX  (CoreMIDI, no loop)
   LEDs (K3 out):      XONE:K3

   Bridge running. Move the K3's controls. Ctrl+C to quit.  (--verbose to see every message)
   ```
   Leave that window open while you play.
7. Open **Rekordbox** in PERFORMANCE mode. It detects `PIONEER DDJ-SX` by its name, so there's no
   controller to choose. If it offers to install a driver, click **Skip**.
8. In **Preferences → Audio**, pick your output again (your interface or the Mac's speakers). Until you
   do, tracks may not load or play. You may need to repeat this each time you open Rekordbox.
9. The first time, the bridge starts with the volume at zero, so move each fader once. Load a track
   and play. 🎛️

> **First time?** You can check Rekordbox on its own, without the K3, with
> `python src/test_send.py --play` (see Utilities).

## Usage

In every new Terminal window, go to the project's folder and activate the environment first:

```bash
source .venv/bin/activate
```

Then:

```bash
python src/main.py            # full bridge (controls + LEDs + startup enable + position memory)
python src/main.py --dry-run  # translate & print only, no virtual device (safe to try first)
python src/main.py --no-leds  # skip LED feedback
python src/main.py --list     # list MIDI ports and exit
```

- Rekordbox 7.3.0 finds the bridge by itself within seconds, even if you restart the bridge.
- **Ctrl+C** stops it cleanly and saves fader/EQ positions. Closing the window does not save them.

## Standalone executable

You can package the bridge as a single executable, so it runs without Python:

```bash
./build_mac.sh    # -> dist/XoneK3Bridge/XoneK3Bridge + config/  (and a .zip)
```

Double‑click `XoneK3Bridge` and it opens in Terminal. The `config` folder must stay next to it. The
same flags (`--list`, `--dry-run`, …) work.

- A build made on Apple silicon does not run on Intel Macs.
- It is not signed with an Apple developer account, so another Mac will block it the first time:
  allow it in **System Settings → Privacy & Security → Open Anyway**.

## Configuration

- `config/xone_k3_input.yaml` — what each K3 control sends (per column / deck), plus the `led_note`
  that colours Play and Cue, and `latching_layers` (Setup, step 3).
- `config/rekordbox_target.yaml` — the name and MIDI codes of the Pioneer controller to emulate, plus
  `startup_enable` (Master Tempo) and hi‑res flags.
- Edit these to remap or extend without touching code.

## Utilities (debugging / learning)

- `python src/monitor.py` — print raw MIDI from the K3, decoded and labelled.
- `python src/test_send.py --play` — pretend to be the Pioneer controller and toggle Play on deck 1
  every 2 seconds, to test Rekordbox without the K3. Stop the bridge and start this
  **before** Rekordbox. Load a track on deck 1: if it starts and stops, Rekordbox accepted the device.
- `python src/test_led.py --note 24` — light K3 LEDs to discover the note→LED→colour mapping.

## Troubleshooting

| What you see | Why | Fix |
|---|---|---|
| `Couldn't find the K3 among the MIDI inputs` | The K3 isn't connected | Plug it in and check it with `python src/main.py --list` |
| `A MIDI port named 'PIONEER DDJ-SX' already exists` | The bridge is already running in another window | Stop that one with Ctrl+C |
| Tracks don't load or play, even with the mouse | Rekordbox has no audio output open | Pick your output again in **Preferences → Audio** (Setup, step 8) |
| Rekordbox ignores the K3 | Rekordbox didn't find the bridge, or your plan doesn't include DJ controllers | Quit Rekordbox, start the bridge, open Rekordbox again. Still nothing: try `test_send.py --play` and check your plan |
| You can't see the volume and EQ controls on screen | Rekordbox hides its mixer panel when a DJ controller connects | Click the icon with three sliders in the bar at the top of Rekordbox |
| Everything moves but there's no sound | The volume is still at zero, or Rekordbox is using the wrong audio device | Move each fader once, then check **Preferences → Audio** |
| **LAYER** does nothing | The K3's Latching Layers aren't set to All Controls | Set them on the K3 (Setup, step 3) |
| **Play** and **Cue** don't light up, but other buttons do | The K3's Latching Layers are on and the bridge doesn't know | Set `latching_layers: true` in `config/xone_k3_input.yaml` and restart the bridge |
| Every press registers twice | Rekordbox is also reading the K3 directly | Delete the K3's assignments (Setup, step 5) |
| The controls work but the K3's LEDs stay off | Your K3 is on another MIDI channel | Run `python src/monitor.py`, move a control and read the first column (`ch`). Put that number in `midi_channel`, in `config/xone_k3_input.yaml` |
| The K3 stops responding after being unplugged | The bridge may not pick it up again by itself | Plug it in and restart the bridge |

## Limitations & notes

- **Still being tested.** Every control, the LEDs and the position memory were tested with a
  simulated K3 and a simulated Rekordbox. With a real K3 and Rekordbox 7.3.0, Play, Cue, Sync,
  loading tracks, loops and headphone cue work; the other controls are still being tested. Only tried on Apple silicon.
- Tested against **Rekordbox 7.3.0** and the K3's factory mapping. Other versions/mappings may need
  tweaks.
- **The bridge calls itself DDJ-SX, not DDJ-SX2**, because Rekordbox 7.3.0 sends no LED feedback to a
  device named DDJ-SX2. The DDJ-SX has no Quantize control, so turn Quantize on with the mouse.
- The **Xone:K3 cannot report its knob/fader positions on startup** (firmware limitation, same
  as the K2). The bridge works around this by remembering positions between runs; if you move
  the physical controls while everything is off, they'll be out of sync until you touch them.
- Rekordbox does **not** expose effect sub‑parameters (e.g. reverb Room Size / Decay) over
  MIDI — only effect depth + beat/time. For fine FX‑parameter control, route audio through
  Ableton (where a real reverb exposes those as MIDI‑mappable parameters).
- Beat FX can be assigned to **decks 1‑4** from the K3, but **not to Master**: the DDJ‑SX
  profile only exposes per‑deck FX‑assign over MIDI (master assign exists only in the DDJ‑1000
  profile, which we can't use because its channel fader is disabled over MIDI).
- This works by matching a supported Pioneer device **name** so Rekordbox loads its native
  MIDI profile. It does not modify or crack Rekordbox. Use at your own risk.

## Credits

- Original project: [FedericoRatcliffe/xone-k3-rekordbox-bridge](https://github.com/FedericoRatcliffe/xone-k3-rekordbox-bridge) (MIT
  License). The mapping and the translation logic come from there; this is the Mac version.
- Inspired by [davr/xoneK2-rbox](https://github.com/davr/xoneK2-rbox) (same idea, for the K2).
- [om1ji/ddj-sb3-rekordbox](https://github.com/om1ji/ddj-sb3-rekordbox) and
  [nkai7/rekordbox-inpulse-200](https://github.com/nkai7/rekordbox-inpulse-200) showed that a
  virtual DDJ port works with Rekordbox 7 on a Mac.
- Virtual MIDI via **CoreMIDI** and [python-rtmidi](https://pypi.org/project/python-rtmidi/).
- Not affiliated with AlphaTheta / Pioneer DJ or Allen & Heath. All trademarks belong to their
  owners.
