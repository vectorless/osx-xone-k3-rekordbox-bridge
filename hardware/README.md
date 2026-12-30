# Xone:K3 controller configuration

`Xone-K3-Factory-Map1.xml` is the **Xone:K3 configuration this bridge expects**. The bridge
translates *specific* MIDI notes/CCs (see `config/xone_k3_input.yaml`), so your K3 must send
exactly those. **Its own factory map already does**, so you only need this file if you changed the
map or want its button colours. You load it into the K3; the Python script doesn't use it.

## How to load it

1. Download the free **Xone Controller Editor** from Allen & Heath:
   https://www.allen-heath.com/hardware/xone-series/xonek3/ (Resources / Downloads).
2. Connect your Xone:K3 by USB and open the editor.
3. Open / import **`Xone-K3-Factory-Map1.xml`** and **send / write** it to the unit.
4. Done — your K3 now sends the mapping the bridge understands.

## What it configures

- **MIDI channel 15** for everything.
- **Layer 1** mapping used by the bridge (see the table in the main [README](../README.md)):
  faders, EQ, encoders, Play/Cue/Sync and the pad grid.
- **LED colours** per button and per layer (the bridge lights these via feedback; the colour
  is defined here, not chosen by the script). The exception is Play and Cue: while Latching Layers
  are off, the script uses their Layer 3 and Layer 2 colours, green and orange.
- Layers 2 and 3 are also mapped (free for future features).

> If you prefer to configure your K3 by hand instead of loading this file, replicate the
> mapping table in the main README. As long as the notes/CCs and channel 15 match
> `config/xone_k3_input.yaml`, the bridge will work.
