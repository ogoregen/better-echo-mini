# better-echo-mini

A better theme for FiiO Snowsky Echo Mini. [Demo](https://ogoregen.github.io/better-echo-mini/)

- Reels at a real cassette's hub positions
- Tape winds across the window as the song plays, replacing the progress bar
- Volume shown by the tape
- Format, quality, favorite, play mode and battery in the status bar
- Ark Pixel font throughout
- Redrawn all icons
- Boot, charging, USB, clock and update screens to match
- Lighter than stock: Less pixels drawn and no more draw calls

Replaces Midnight Black and Cherry Blossom. Firmware V4.0.0, 8GB model

## Build

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./build.sh path/to/HIFIEC40.IMG
```

Takes FiiO's stock V4.0.0 image (not included) and writes a checked `build/HIFIEC40.IMG`.

## Install

Modified firmware, at your own risk. Updating may wipe the internal storage, so back up your music first.

1. Charge the player and take out the SD card.
2. Copy `build/HIFIEC40.IMG` to the root of the internal storage.
3. Eject and restart. The update runs on its own.
4. Pick Midnight Black in System Settings > Interface Style.

To go back, do the same with FiiO's stock `HIFIEC40.IMG`.

## License

[MIT-0](LICENSE). [Ark Pixel](https://github.com/TakWolf/ark-pixel-font) font by TakWolf, [SIL OFL 1.1](fonts/OFL.txt).
