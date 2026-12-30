# MIDI Reference — K3 (input) and emulated DDJ-SX (output)

## How to read Pioneer's codes (from the official CSV)

Rekordbox's `.midi.csv` files list the codes as 4 hex digits, e.g. `900B` or `B013`.
Read them as **status byte + data byte**:

- `9x` = **Note On** on channel `x`  → `900B` = Note On, channel 1, note `0x0B` (11)
- `Bx` = **Control Change** on channel `x` → `B013` = CC, channel 1, control `0x13` (19)

And the key to Pioneer's multi-deck setup: **each deck is a different MIDI channel**.
A "per deck" control (deck1..deck4 = 0,1,2,3) uses the same number on channels 1..4:

| Deck | Note On | CC   |
|------|---------|------|
| 1    | `90`    | `B0` |
| 2    | `91`    | `B1` |
| 3    | `92`    | `B2` |
| 4    | `93`    | `B3` |

## Full K3 → DDJ-SX mapping (what we emulate)

### Normal layer (deck = MIDI channel; the browser's controls are on channel 7 / mido 6)

| K3 function             | The K3 sends       | DDJ-SX emulates        | Code                      |
|-------------------------|--------------------|------------------------|---------------------------|
| Play/Pause              | Note 24-27         | PlayPause              | Note `0x0B` (11)          |
| Cue                     | Note 28-31         | Cue                    | Note `0x0C` (12)          |
| Sync                    | Note 32-35         | Sync                   | Note `0x58` (88)          |
| EQ High                 | CC 4-7             | EQHigh                 | CC `0x07` (7)             |
| EQ Mid                  | CC 8-11            | EQMid                  | CC `0x0B` (11)            |
| EQ Low                  | CC 12-15           | EQLow                  | CC `0x0F` (15)            |
| Fader (volume)          | CC 16-19           | ChannelFader (HiRes)   | CC `0x13` (19)            |
| Encoder PUSH (loop on)  | Note 52-55         | AutoLoop On/Off        | Note `0x14` (20)          |
| Encoder TURN (loop size)| CC 0-3 (relative)  | LoopHalf / LoopDouble  | Note `0x12`/`0x13`        |
| Headphone Cue (row 1)   | Note 36-39         | HeadphoneCue           | Note `0x54` (84)          |
| Browse (scroll turn)    | CC 21 (relative)   | Browse (Rotary)        | CC `0x40` (64), channel 7 |
| Scroll PUSH             | Note 14            | Forward (enter folder) | Note `0x41` (65), channel 7 |
| EQ High kill            | Note 48-51         | (kill) EQHigh to 0 / restore | CC `0x07` (7)       |
| EQ Mid kill             | Note 44-47         | (kill) EQMid to 0 / restore | CC `0x0B` (11)       |
| EQ Low kill             | Note 40-43         | (kill) EQLow to 0 / restore | CC `0x0F` (15)       |

> **EQ kill** is done in software: the button sends that EQ band to 0 (kill), and pressing it again
> restores the physical knob's last value (reusing the position memory). Moving the knob also brings
> the band back. For the LED, set the button to **LED MODE = REMOTE** in the Xone editor: the bridge
> lights it while the band is killed.

### SHIFT layer (hold the SHIFT button = Note 15)

The K3 **doesn't change its codes** with SHIFT: the bridge keeps `shift_pressed` as internal state
(Note 15 is caught and NOT passed on to Rekordbox) and applies the `shift_map`.

| Combo                        | DDJ-SX emulates                  | Code                                |
|------------------------------|----------------------------------|-------------------------------------|
| SHIFT + encoder TURN (col X) | JogSearch (scrub the track), Deck X | CC `0x1F` (31), the deck's channel |
| SHIFT + encoder PUSH (col X) | Load Track to Deck X             | Note `0x46`-`0x49` (70-73), channel 7 |
| SHIFT + scroll PUSH          | Back (close folder / up a level) | Note `0x65` (101), channel 7        |

> **JogSearch** is a "Difference" (relative) control and inverts the sign compared with standard two's
> complement: that's why `value 120` = forward and `value 8` = back. The size of the step sets the
> scrub speed (a bigger step is faster).

> The **browser** controls (Browse, Forward, Back, Load) are on **channel 7** (1-based; 0-based in
> mido = 6), the DDJ's "browser" section. For **Load**, the NOTE sets the DECK (70-73), not the
> channel (unlike the rest, where deck = channel).

### Expanding the library view: NOT possible from the K3

The "BROWSE VIEW" function (expand/collapse the library) only exists on the DDJ-1000/400/800, which
Rekordbox detects over **USB** (not by MIDI port name, so they can't be emulated); the DDJ-SX doesn't
have it; and Rekordbox **ignores keystrokes injected** by software. Use the **physical space bar** on
the keyboard.

## Layer 2 (FX): the mapping in use

With **Latching Layers = "All Controls"**, the K3 sends different codes in Layer 2 (same physical
controls; the bridge keeps no layer state, it just maps the new codes).
"Option B" layout: top knobs = filter per channel; encoders col 1/2 = the 2 Beat FX units; 2nd knob =
depth; 1st button = on/off.

### Sound Color FX (filter per channel): the top knobs

| K3 (Layer 2) | Sends | DDJ-SX emulates | Code (channel 7 / mido 6) |
|---|---|---|---|
| Top knob col 1 | CC 26 | CFX channel 1 | CC `0x17` (23), HiRes |
| Top knob col 2 | CC 27 | CFX channel 2 | CC `0x18` (24), HiRes |
| Top knob col 3 | CC 28 | CFX channel 3 | CC `0x19` (25), HiRes |
| Top knob col 4 | CC 29 | CFX channel 4 | CC `0x1A` (26), HiRes |

> Centre (64) = filter off. The **type** (Filter / Noise / Echo / Pitch) is chosen in Rekordbox (the
> CFX row); if no type is selected, the knobs do nothing.

### Beat FX: col 1 = FX1 (channel 5), col 2 = FX2 (channel 6)

| Function | K3 col 1 | K3 col 2 | DDJ-SX emulates | FX1 / FX2 code |
|---|---|---|---|---|
| Select (next effect) | Note 88 | Note 89 | FXx-1 Select | Note `0x63` (99), ch 5 / ch 6 |
| Beat/time (relative) | CC 22 | CC 23 | FXx Beat up/down | CC `0x00` (0), ch 5 / ch 6 |
| Depth (amount) | CC 30 | CC 31 | FXx-1 Depth (HiRes) | CC `0x02` (2), ch 5 / ch 6 |
| On/Off (with LED) | Note 84 | Note 85 | FXx-1 On/Off | Note `0x47` (71), ch 5 / ch 6 |

### SHIFT in Layer 2 = channel assign

The **SHIFT button sends Note 19 in Layer 2** (Note 15 in Layer 1; the same +4 pattern as the LAYER
button). With SHIFT + encoder turn (col 1/2), the bridge cycles that Beat FX unit's assigned channel:

| Combo | Effect | Code (channel 7 / mido 6) |
|---|---|---|
| SHIFT + encoder turn col 1 | FX1: channel 1→2→3→4→1 | Notes `0x4C`-`0x4F` (76-79) |
| SHIFT + encoder turn col 2 | FX2: channel 1→2→3→4→1 | Notes `0x50`-`0x53` (80-83) |

> The DDJ-SX's assign is a **toggle** (each note turns that channel on/off), not "radio". To make it
> "move", the bridge **turns the previous channel off and the new one on** at each step, and keeps the
> current index (it starts at FX1→CH1, FX2→CH2, and catches up from Rekordbox's feedback if you change
> it with the mouse). **Master isn't possible** over MIDI with the DDJ-SX (it only exposes CH1-4).

## FX in Rekordbox: how far MIDI goes (important)

Going by the official CSV files, this is how Rekordbox handles effects over MIDI:

**Beat FX** (an effects unit per deck/channel) exposes ONLY:
- **Selecting** the effect (REVERB is one of ~15: echo, delay, flanger, etc.).
  In the CSV: `FX1-1Select.REVERB` = a button that selects reverb.
- **Effect Depth**: ONE continuous knob (`FX1-1` = "Effect Depth"). It's the "how much".
- **Beat / Time**: beat up/down (the effect's rhythmic division).
- **On/Off** and **Release FX**.

**Sound Color FX** (Noise / Echo / Pitch / Filter): one "Depth" knob per channel (`CFXParameter`).

### What does NOT exist in Rekordbox's MIDI

There's no MIDI target for **Room Size**, **Decay**, **Feedback** or an effect's internal parameters.
Searching for `room` / `decay` in Rekordbox 7.3.0's 70 mapping files gives no results. Those knobs
live ONLY in Rekordbox's own interface; the software doesn't expose them over MIDI. It isn't a
hardware limit the bridge could work around: Rekordbox simply doesn't listen for it.

### The route to real Room Size / Decay: Ableton

A real reverb (e.g. Ableton's Reverb device) DOES expose Room Size, Decay Time, Predelay, etc. as
parameters you can automate or map to MIDI. If you want those knobs under your fingers, route the
audio through Ableton and have the bridge send MIDI to those parameters.
