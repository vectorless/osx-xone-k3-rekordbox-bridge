"""
coremidi_port.py — Virtual MIDI port for macOS.

macOS has virtual ports built in (CoreMIDI), so there's no driver to install: python-rtmidi creates
them directly. OUR program IS the device: Rekordbox's feedback comes to us and isn't echoed back.
NO loop.

(macOS's "IAC Driver" does NOT work for this: it's a loopback, so it would send Rekordbox its own
feedback.)
"""
from __future__ import annotations

import queue

import rtmidi


class VirtualMidiPort:
    """Our own virtual MIDI port. macOS and Rekordbox see it as `name`."""

    def __init__(self, name: str):
        self.name = name
        if name in rtmidi.MidiIn().get_ports():
            raise OSError(
                f"A MIDI port named '{name}' already exists. "
                f"Is the bridge already running in another window, or is a real one connected?"
            )
        self._rx: queue.SimpleQueue = queue.SimpleQueue()
        self._out = rtmidi.MidiOut(name=name)   # what Rekordbox listens to (controls)
        self._in = rtmidi.MidiIn(name=name)     # where Rekordbox writes (LED feedback)
        self._in.ignore_types(sysex=False, timing=True, active_sense=True)
        self._in.set_callback(lambda event, _data=None: self._rx.put(bytes(event[0])))
        self._out.open_virtual_port(name)
        self._in.open_virtual_port(name)

    def send(self, data) -> None:
        """Send raw MIDI bytes (e.g. mido's bytes(msg.bytes())) to Rekordbox."""
        self._out.send_message(list(data))

    def get(self):
        """Wait for data from Rekordbox (LED feedback). Returns bytes, or None if the port closed."""
        return self._rx.get()

    def close(self) -> None:
        self._in.close_port()
        self._out.close_port()
        self._rx.put(None)   # releases the thread that's waiting in get()
