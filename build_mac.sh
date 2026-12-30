#!/bin/bash
# build_mac.sh — Builds the bridge's macOS executable with PyInstaller.
#
# Usage (from the project's folder, with .venv already created):
#     ./build_mac.sh
#
# Result:
#     dist/XoneK3Bridge/XoneK3Bridge   <- the executable (a single file)
#     dist/XoneK3Bridge/config/        <- YAML mappings, editable without rebuilding
#     dist/XoneK3Bridge-mac.zip        <- all of the above, ready to share
#
# It runs on the same kind of Mac it was built on (Apple silicon or Intel).

set -euo pipefail
cd "$(dirname "$0")"

python=".venv/bin/python"
if [ ! -x "$python" ]; then
    echo "Couldn't find $python. Create the environment first: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt" >&2
    exit 1
fi

"$python" -m pip install -q -r requirements.txt pyinstaller

name="XoneK3Bridge"
out="dist/$name"
rm -rf "$out"

# --bootloader-ignore-signals: with --onefile there are two processes (one unpacks, the other is the
# bridge). In Terminal, Ctrl+C reaches both, and the first one also passes it on to the second: the
# bridge got it twice and died BEFORE saving the fader/EQ positions.
# mido loads its backend (rtmidi) dynamically, so we have to name it here.
"$python" -m PyInstaller --noconfirm --clean --onefile --console \
    --bootloader-ignore-signals \
    --name "$name" \
    --distpath "$out" \
    --workpath build \
    --specpath build \
    --paths src \
    --hidden-import mido.backends.rtmidi \
    --collect-submodules rtmidi \
    src/main.py

# config/ goes next to the executable (not inside), so you can edit the mapping without rebuilding.
cp -R config "$out/config"

zip="dist/$name-mac.zip"
rm -f "$zip"
ditto -c -k --norsrc --noextattr --keepParent "$out" "$zip"

echo
echo "Done:"
echo "  $out/$name"
echo "  $zip"
