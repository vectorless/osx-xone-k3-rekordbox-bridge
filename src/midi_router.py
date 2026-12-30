"""
midi_router.py — Core of the bridge. Translates K3 messages into "Pioneer DDJ-SX" messages.

Reads two maps:
  - config/xone_k3_input.yaml    : what each K3 control sends (per column/deck)
  - config/rekordbox_target.yaml : which DDJ-SX code to emulate per function (deck = MIDI channel)

The K3 sends EVERYTHING on channel 15 (0-based in mido = 14). We don't filter by channel: each
control is identified by its CC/Note number. The deck (column) is the INDEX in the input map's
list, and that deck sets the output CHANNEL (Pioneer: deck1=ch0 ... deck4=ch3).
"""
from __future__ import annotations

import sys
from pathlib import Path

import mido
import yaml

# Project root. Packaged with PyInstaller, it's the executable's folder: config/ (editable) and
# state/ go there. Run from source, it's the repo's folder.
if getattr(sys, "frozen", False):
    ROOT = Path(sys.executable).resolve().parent
else:
    ROOT = Path(__file__).resolve().parent.parent
INPUT_CFG = ROOT / "config" / "xone_k3_input.yaml"
TARGET_CFG = ROOT / "config" / "rekordbox_target.yaml"


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def relative_direction(value: int) -> int:
    """Read a relative CC (two's complement) -> +1 (CW), -1 (CCW) or 0.

    1..63 = +1, 65..127 = -1, 0 and 64 = 0. With its factory map the K3 sends 1 and 127.
    If your encoders behave differently, run monitor.py, turn one and look at the values it sends;
    if they aren't two's complement, adjust this function.
    """
    if value in (0, 64):
        return 0
    return 1 if value < 64 else -1


class MidiRouter:
    def __init__(self, input_cfg: dict, target_cfg: dict):
        self.target_map = target_cfg.get("map", {})
        self.deck_to_channel = target_cfg.get("target", {}).get("deck_to_channel", [0, 1, 2, 3])
        # lookup: (type, number) -> (function, deck_idx)
        self.lookup: dict = {}
        for func, ctrl in (input_cfg.get("controls") or {}).items():
            ttype = ctrl.get("type")
            kind = ctrl.get("kind")
            numbers = ctrl.get("cc") if ttype == "cc" else ctrl.get("note")
            for deck_idx, num in enumerate(numbers or []):
                self.lookup[(ttype, num)] = (func, deck_idx, kind)

        # --- Feedback the other way: Rekordbox (DDJ-SX) -> K3 LED ---
        self.input_controls = input_cfg.get("controls") or {}
        # The K3's channel (0-based). It's 1-based in the YAML (15) -> mido 14.
        self.k3_channel = int(input_cfg.get("device", {}).get("midi_channel", 15)) - 1
        # `led_note` (Play green, Cue orange) uses notes from other layers. With Latching Layers on,
        # the K3 doesn't show those in Layer 1, so then we send the normal note.
        self.led_colours = not input_cfg.get("device", {}).get("latching_layers", False)
        # The target's (type, number) -> function, to recognise what Rekordbox sends.
        self.target_reverse = {
            (t["type"], t["number"]): func
            for func, t in self.target_map.items()
            if "type" in t and "number" in t
        }
        # MIDI channel -> deck index (to know which K3 column to light).
        self.channel_to_deck = {ch: i for i, ch in enumerate(self.deck_to_channel)}

        # --- SHIFT: internal state (SHIFT doesn't change the codes of the K3's OTHER controls, so we
        # keep track of it here). NOTE: the SHIFT button itself sends a DIFFERENT note in each layer
        # (Latching Layers): 15 in Layer 1, 19 in Layer 2. They all count as SHIFT.
        shift_cfg = input_cfg.get("device", {}).get("shift_note", 15)
        self.shift_notes = {int(n) for n in shift_cfg} if isinstance(shift_cfg, list) else {int(shift_cfg)}
        self.shift_pressed = False
        # With SHIFT held, these controls do something else (function -> alternative target).
        self.shift_map = target_cfg.get("shift_map") or {}

        # --- FX channel assign (SHIFT + encoder in Layer 2): each unit's assignment cycle ---
        # Config: a shift_map target with `cycle` = one list of assign notes per unit (FX1, FX2).
        # The index starts at Rekordbox's defaults (FX1->CH1, FX2->CH2) and corrects itself from
        # Rekordbox's feedback (if you change the assignment with the mouse, it catches up).
        self.fx_assign_cycle = []
        self.fx_assign_channel = None
        for t in self.shift_map.values():
            if isinstance(t, dict) and "cycle" in t:
                self.fx_assign_cycle = t["cycle"]
                self.fx_assign_channel = t.get("channel", 6)
        self.fx_assign_idx = {u: min(u, len(notes) - 1)
                              for u, notes in enumerate(self.fx_assign_cycle)}

        # --- States to force ON at startup (Master Tempo) ---
        self.startup_enable = target_cfg.get("startup_enable") or {}
        # (type, number) -> (function, scope)
        self.startup_reverse = {
            ("note", s["number"]): (func, s.get("scope", "per_deck"))
            for func, s in self.startup_enable.items()
            if s.get("type") == "note"
        }

        # --- EQ kill: the bands "killed" on each deck: {(eq_func, deck): True} ---
        self.killed: dict = {}
        self.led_sender = None    # set by main.py: turns the K3's LEDs on/off (thread-safe)
        # (eq_func, deck) -> note of the K3's kill button, to turn its LED off when the band is back.
        self.kill_led_note: dict = {}
        for kfunc, ktarget in self.target_map.items():
            if isinstance(ktarget, dict) and "kill" in ktarget:
                notes = (self.input_controls.get(kfunc) or {}).get("note") or []
                for deck, note in enumerate(notes):
                    self.kill_led_note[(ktarget["kill"], deck)] = note

        # --- Positions of the absolute controls (faders/EQ), to restore them after a restart ---
        # We start from safe defaults; main.py then puts the values saved on disk on top.
        self.positions: dict = {}
        for func, ctrl in self.input_controls.items():
            if ctrl.get("type") == "cc" and ctrl.get("kind") == "absolute" and "default" in ctrl:
                for deck in range(len(ctrl.get("cc") or [])):
                    self.positions[(func, deck)] = ctrl["default"]

    @staticmethod
    def _key(msg):
        if msg.type == "control_change":
            return ("cc", msg.control), msg.value
        if msg.type in ("note_on", "note_off"):
            return ("note", msg.note), msg.velocity
        return None, None

    def translate(self, msg) -> list:
        """Return the list of mido messages to send to Rekordbox as the DDJ-SX (may be empty)."""
        # SHIFT: internal state. We catch its note (one per layer) and do NOT pass it on.
        if msg.type in ("note_on", "note_off") and msg.note in self.shift_notes:
            self.shift_pressed = msg.type == "note_on" and msg.velocity > 0
            return []

        key, value = self._key(msg)
        if key is None or key not in self.lookup:
            return []
        func, deck_idx, kind = self.lookup[key]

        # With SHIFT held, some controls use an alternative target (shift_map).
        if self.shift_pressed and func in self.shift_map:
            target = self.shift_map[func]
            kind = target.get("kind", kind)
        else:
            target = self.target_map.get(func)
        if not target:
            return []

        # EQ kill: toggles the band -> to 0 (kill) / back to the knob's position.
        # Reuses `positions` (what we remember of the physical knob). Only when pressed.
        if "kill" in target:
            if msg.type == "note_on" and msg.velocity > 0:
                eq_func = target["kill"]
                eq_target = self.target_map.get(eq_func)
                if not eq_target:
                    return []
                k = (eq_func, deck_idx)
                self.killed[k] = not self.killed.get(k, False)
                if self.led_sender:   # the button's LED: on = band killed
                    self.led_sender(msg.note, self.killed[k])
                value = 0 if self.killed[k] else self.positions.get(k, 64)
                return self._cc_messages(eq_target, self._channel(eq_target, deck_idx), value, deck_idx)
            return []

        channel = self._channel(target, deck_idx)

        # 0) SHIFT + encoder (L2): cycle the Beat FX's assigned channel (CH1->2->3->4->CH1).
        # `cycle` holds that unit's assign notes; the current index is in fx_assign_idx (it starts
        # at Rekordbox's defaults, and the feedback in translate_feedback keeps it in sync).
        if "cycle" in target:
            direction = relative_direction(value)
            if direction == 0:
                return []
            notes = target["cycle"][deck_idx] if deck_idx < len(target["cycle"]) else []
            if not notes:
                return []
            prev = self.fx_assign_idx.get(deck_idx, 0)
            idx = (prev + direction) % len(notes)
            self.fx_assign_idx[deck_idx] = idx
            # The DDJ-SX's assign is a TOGGLE (each note turns that channel on/off), NOT "radio". To
            # make it "move" from channel to channel, we turn the previous one off and the new one
            # on; if we only turned the new one on, more and more channels would stay on.
            out = []
            if idx != prev:
                out += self._pulse(notes[prev], channel)   # turns the previous channel off
            out += self._pulse(notes[idx], channel)          # turns the new one on
            return out

        # 1) Relative encoder -> pulse (loop half/double) or CC with a value (browse), by direction.
        if target.get("relative"):
            direction = relative_direction(value)
            if direction == 0:
                return []
            side = target["cw"] if direction > 0 else target["ccw"]
            return self._side_messages(side, channel)

        # 2) Absolute CC (EQ, fader). We save the position to restore it after a restart.
        if target["type"] == "cc":
            self.positions[(func, deck_idx)] = value
            if self.killed.pop((func, deck_idx), None):   # it was killed -> bring it back + LED off
                note = self.kill_led_note.get((func, deck_idx))
                if note is not None and self.led_sender:
                    self.led_sender(note, False)
            return self._cc_messages(target, channel, value, deck_idx)

        # 3) Note (play/cue/sync/loop-on/headphone-cue/load). `notes` = one note per deck.
        if target["type"] == "note":
            number = target["notes"][deck_idx] if "notes" in target else target["number"]
            is_press = msg.type == "note_on" and msg.velocity > 0
            if kind == "gate":
                # "Gate" (Cue): press and hold -> on when pressed, off when released.
                if is_press:
                    return [mido.Message("note_on", channel=channel, note=number, velocity=127)]
                return [mido.Message("note_off", channel=channel, note=number, velocity=0)]
            # "Trigger": one clean tap (on+off) when pressed; the release is ignored.
            if is_press:
                return self._pulse(number, channel)
            return []

        return []

    def _channel(self, target: dict, deck: int) -> int:
        """The target's channel: per deck if it has `channels` (e.g. FX1=ch4, FX2=ch5), fixed if it
        has `channel` (browse/load/CFX are global), otherwise the deck's (Pioneer: deck=channel)."""
        if "channels" in target:
            chans = target["channels"]
            return chans[deck] if deck < len(chans) else chans[0]
        if "channel" in target:
            return target["channel"]
        return self.deck_to_channel[deck] if deck < len(self.deck_to_channel) else 0

    @staticmethod
    def _side_messages(side: dict, channel: int) -> list:
        """One side of a relative encoder -> note pulse (loop) or CC with a value (browse)."""
        if side["type"] == "note":
            return MidiRouter._pulse(side["number"], channel)
        return [mido.Message("control_change", channel=channel,
                             control=side["number"], value=side.get("value", 0))]

    def translate_feedback(self, msg) -> list:
        """Feedback from Rekordbox (DDJ-SX) -> LED messages for the K3.

        Rekordbox sends, for example, note_on 900B (deck 1 play ON) / velocity 0 (OFF). We map it to
        the K3 note for that function+deck and send it to the K3's output (turns the LED on/off).
        The colours are already set per button/layer in the editor. If the control has a `led_note`
        (Play and Cue), we send that note instead of the normal one: it's the same button in another
        colour. Never both together, because the K3 sometimes ends up showing the wrong colour.
        """
        if msg.type == "control_change":
            key, on, ch = ("cc", msg.control), msg.value, msg.channel
        elif msg.type in ("note_on", "note_off"):
            on = msg.velocity if msg.type == "note_on" else 0
            key, ch = ("note", msg.note), msg.channel
        else:
            return []

        # FX channel assign: Rekordbox reports which channel each unit has (velocity>0). This keeps
        # the SHIFT+encoder cycle in sync even if you change the assignment with the mouse.
        if key[0] == "note" and ch == self.fx_assign_channel and on > 0:
            for unit, notes in enumerate(self.fx_assign_cycle):
                if key[1] in notes:
                    self.fx_assign_idx[unit] = notes.index(key[1])

        func = self.target_reverse.get(key)
        if func is None:
            return []
        notes = (self.input_controls.get(func) or {}).get("note")
        if not notes:
            return []   # that function has no LED on the K3 (e.g. EQ/fader/depth are CCs)
        target = self.target_map.get(func) or {}
        if "channels" in target:
            # Per-channel target (e.g. FX1=ch4, FX2=ch5): the column index is the channel's position
            # in `channels` -> FX1 (ch4) lights column 1, FX2 (ch5) column 2.
            chans = target["channels"]
            deck = chans.index(ch) if ch in chans else None
        else:
            deck = self.channel_to_deck.get(ch)
            if deck is None:
                # A channel that isn't a deck: if the control is global (just one note), use 0.
                deck = 0 if len(notes) == 1 else None
        if deck is None or deck >= len(notes):
            return []

        velocity = 127 if on > 0 else 0
        colours = (self.input_controls[func].get("led_note") or []) if self.led_colours else []
        note = colours[deck] if deck < len(colours) else notes[deck]
        return [mido.Message("note_on", channel=self.k3_channel, note=note, velocity=velocity)]

    def feedback_enforce(self, msg, done: set) -> list:
        """At startup, force Master Tempo ON (plug-and-play on any Mac).

        Uses Rekordbox's feedback to know the real state: if Rekordbox reports it OFF, returns the
        toggle that turns it on. Acts only ONCE per target (marked in `done`), so it doesn't fight
        you if you turn it off by hand later.
        Returns (messages_for_rekordbox, log_text), or ([], "") if there's nothing to do.
        """
        if msg.type not in ("note_on", "note_off"):
            return [], ""
        spec = self.startup_reverse.get(("note", msg.note))
        if spec is None:
            return [], ""
        func, scope = spec
        deck = self.channel_to_deck.get(msg.channel)
        if deck is None:
            return [], ""
        marker = (func,) if scope == "once" else (func, deck)
        if marker in done:
            return [], ""
        done.add(marker)                       # seen: we won't touch it again

        state_on = msg.type == "note_on" and msg.velocity > 0
        if state_on:
            return [], ""                       # already ON, nothing to do

        ch = self.deck_to_channel[deck]
        toggle = [
            mido.Message("note_on", channel=ch, note=msg.note, velocity=127),
            mido.Message("note_off", channel=ch, note=msg.note, velocity=0),
        ]
        where = "global" if scope == "once" else f"deck {deck + 1}"
        return toggle, f"[startup] {func} was OFF ({where}) -> turning it on"

    def replay_positions(self) -> list:
        """Messages that restore the last fader/EQ positions in Rekordbox (after a restart)."""
        out: list = []
        for (func, deck), value in self.positions.items():
            target = self.target_map.get(func)
            if not target or target.get("type") != "cc":
                continue
            channel = self._channel(target, deck)
            out += self._cc_messages(target, channel, value, deck)
        return out

    @staticmethod
    def _cc_messages(target: dict, channel: int, value: int, deck: int = 0) -> list:
        """Absolute CC -> message(s). HiRes sends MSB (CC N) + LSB (CC N+32), scaled to 14 bits.
        The CC number can be per deck (`numbers: [...]`, e.g. Sound Color FX: one CC per channel)."""
        number = target.get("number")
        if "numbers" in target:
            nums = target["numbers"]
            number = nums[deck] if deck < len(nums) else nums[0]
        if target.get("hires"):
            v14 = round(value / 127 * 16383)
            return [
                mido.Message("control_change", channel=channel, control=number, value=(v14 >> 7) & 0x7F),
                mido.Message("control_change", channel=channel, control=number + 32, value=v14 & 0x7F),
            ]
        return [mido.Message("control_change", channel=channel, control=number, value=value)]

    @staticmethod
    def _pulse(note: int, channel: int) -> list:
        """One button "tap": note_on 127 + note_off 0 (for triggers such as half/double)."""
        return [
            mido.Message("note_on", channel=channel, note=note, velocity=127),
            mido.Message("note_off", channel=channel, note=note, velocity=0),
        ]
