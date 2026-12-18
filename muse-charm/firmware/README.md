# Firmware look: military theme + Shlompi avatar

For Meta's Muse Gadget SDK (`facebookincubator/muse-gadget-sdk`, tested on commit `1ed2f5a`), M5Stack StopWatch.

| File | What it is |
|---|---|
| `military-theme.patch` | UI changes: olive/sand/amber palette, compass ticks, square page dots, amber mic ring, and a face-only home (the dog fills the screen, a small clock above, no on-screen Speaker/Call discs). Set `MUSE_HOME_FACE_ONLY` to 0 in `muse_home.c` for the earlier layout with the date, brackets, `K9-01` tag and state word |
| `muse_pixel.c` | Shlompi as the avatar (30 frames from `assets/shlompi-motion`), with idle, listening, thinking, speaking, happy, error and off poses |
| `make_shlompi_avatar.py`, `shlompi_pixel.c.in` | Regenerate `muse_pixel.c` |
| `sim-home.png`, `sim-screens.png` | Output of the SDK's own UI simulator (StopWatch profile) with both applied |

## Apply

```sh
git clone https://github.com/facebookincubator/muse-gadget-sdk && cd muse-gadget-sdk
git checkout 1ed2f5a
git apply /path/to/military-theme.patch
mkdir -p esp32/components/muse/avatar
cp /path/to/muse_pixel.c esp32/components/muse/avatar/
cd esp32 && tools/muse/board.sh build stopwatch   # needs ESP-IDF v6.0.3
```

Checked only in the simulator. Not yet built with ESP-IDF or run on a real board.
The palette is tuned for the Dark appearance (the default on AMOLED).
